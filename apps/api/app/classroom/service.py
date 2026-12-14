import uuid
from datetime import timedelta
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.academic.models import Group, Offering, ProgramSubject, Subject
from app.academic.service import require_manager
from app.classroom import models as m
from app.classroom import repository as repo
from app.classroom import schemas as s
from app.classroom.grading import attempt_questions, objective_grade
from app.classroom.policies import group_access
from app.identity_access.models import InstitutionMembership, now_utc
from app.identity_access.policies import require_institution
from app.students.repository import active_enrollment
from app.tenancy.repository import audit

REUSED_MATERIALS = "_reused_material_ids"
REUSE_ROOT = "_reuse_root"


def activity_content(item: m.Activity) -> dict:
    return {
        key: value
        for key, value in item.content.items()
        if key not in ("snapshots", REUSED_MATERIALS, REUSE_ROOT)
    }


async def required(session, model, institution, item_id, lock=False):
    item = await repo.scoped(session, model, institution, item_id, lock=lock)
    if item is None:
        raise HTTPException(404, "Resource unavailable")
    return item


async def participant(
    session: AsyncSession, actor, institution, group, data: s.ParticipantIn
):
    async with session.begin():
        await require_manager(session, actor, institution)
        from app.academic.models import Group

        await required(session, Group, institution, group)
        membership = await required(
            session, InstitutionMembership, institution, data.membership_id
        )
        if membership.status != "active":
            raise HTTPException(422, "Active membership required")
        if data.status == "active" and not await active_enrollment(
            session, institution, membership.user_id, group
        ):
            raise HTTPException(422, "Active enrollment required")
        # Serialize all changes of classroom access for this membership.
        await required(
            session, InstitutionMembership, institution, membership.id, lock=True
        )
        item = await session.scalar(
            select(m.Participant).where(
                m.Participant.group_id == group,
                m.Participant.membership_id == membership.id,
            )
        )
        if item is None:
            item = m.Participant(
                institution_id=institution, group_id=group, membership_id=membership.id
            )
            session.add(item)
        item.status = data.status
        item.team_key = data.team_key
        await session.flush()
        audit(
            session,
            actor,
            "classroom.access.changed",
            institution_id=institution,
            target_id=item.id,
            reason=data.status,
        )
    return item


async def question(
    session: AsyncSession, actor, institution, group, data: s.QuestionIn, previous=None
):
    async with session.begin():
        await group_access(session, actor, institution, group, write=True)
        await required(session, Subject, institution, data.subject_id)
        level_id = await session.scalar(
            select(ProgramSubject.level_id)
            .select_from(Group)
            .join(Offering, Offering.id == Group.offering_id)
            .join(ProgramSubject, ProgramSubject.id == Offering.program_subject_id)
            .where(Group.id == group, Group.institution_id == institution)
        )
        origin_level = str(level_id) if level_id is not None else None
        version = 1
        family_id = uuid.uuid4()
        provenance = {}
        if data.generation_job_id:
            from app.classroom.generation import provenance as generation_provenance

            provenance = await generation_provenance(
                session,
                actor,
                institution,
                group,
                data.generation_job_id,
                data.generation_index,
            )
        prior_media = {}
        if previous:
            old = await required(session, m.Question, institution, previous, lock=True)
            if old.author_id != actor:
                raise HTTPException(403, "Only the author may version this question")
            latest = await session.scalar(
                select(m.Question.version)
                .where(m.Question.family_id == old.family_id)
                .order_by(m.Question.version.desc())
                .limit(1)
            )
            if latest != old.version:
                raise HTTPException(409, "Version the latest question")
            prior_media = {
                (entry["id"], entry["kind"]): entry.get(
                    "group_id", old.content.get("media_group_id", str(group))
                )
                for entry in old.content.get("media", [])
            }
            family_id, version = old.family_id, old.version + 1
            origin_level = old.content.get("origin_level_id")
            if not provenance:
                provenance = {
                    key: old.content[key]
                    for key in ("sources", "generation_model")
                    if key in old.content
                }
        item = m.Question(
            institution_id=institution,
            subject_id=data.subject_id,
            author_id=actor,
            family_id=family_id,
            version=version,
            content={
                **data.model_dump(mode="json"),
                **provenance,
                "origin_level_id": origin_level,
                "media": [
                    {
                        **entry.model_dump(mode="json"),
                        "group_id": prior_media.get(
                            (str(entry.id), entry.kind), str(group)
                        ),
                    }
                    for entry in data.media
                ],
            },
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "question.version.created",
            institution_id=institution,
            target_id=item.id,
        )
    return item


async def create_activity(
    session: AsyncSession,
    actor,
    institution,
    group,
    data: s.ActivityIn,
    publish_now=False,
    *,
    generation_id: uuid.UUID | None = None,
):
    async with session.begin():
        await group_access(session, actor, institution, group, write=True)
        activity_id = uuid.uuid4()
        if generation_id:
            job = await repo.generation_job(
                session, institution, group, actor, generation_id, lock=True
            )
            if job is None or job.status != "ready" or job.usage.get("discarded"):
                raise HTTPException(404, "Generation unavailable")
            if publish_now:
                raise HTTPException(422, "Save generated activities as drafts")
            activity_id = uuid.uuid5(generation_id, "teacher-activity")
            existing = await repo.scoped(session, m.Activity, institution, activity_id)
            job.usage = {**job.usage, "history_hidden": True}
            if existing is not None:
                return existing
        item = m.Activity(
            id=activity_id,
            institution_id=institution,
            group_id=group,
            author_id=actor,
            content=data.model_dump(mode="json"),
        )
        session.add(item)
        await session.flush()
        session.add(
            m.ActivityRevision(
                activity_id=item.id, revision=1, content=item.content, actor_id=actor
            )
        )
        audit(
            session,
            actor,
            "activity.created",
            institution_id=institution,
            target_id=item.id,
        )
        if publish_now:
            await publish_draft(session, actor, institution, item)
    return item


async def update_activity(
    session: AsyncSession,
    actor,
    institution,
    activity_id,
    data: s.UpdateActivity,
    publish_now=False,
):
    async with session.begin():
        item = await required(session, m.Activity, institution, activity_id, lock=True)
        await group_access(session, actor, institution, item.group_id, write=True)
        if item.status != "draft" or item.revision != data.revision:
            raise HTTPException(409, "Published or stale activity is immutable")
        item.content = {
            **data.content.model_dump(mode="json"),
            **{
                key: item.content[key]
                for key in (REUSED_MATERIALS, REUSE_ROOT)
                if key in item.content
            },
        }
        item.revision += 1
        session.add(
            m.ActivityRevision(
                activity_id=item.id,
                revision=item.revision,
                content=item.content,
                actor_id=actor,
            )
        )
        audit(
            session,
            actor,
            "activity.revised",
            institution_id=institution,
            target_id=item.id,
        )
        if publish_now:
            await publish_draft(session, actor, institution, item)
    return item


async def reuse_activity(
    session: AsyncSession, actor, institution, source_id, data: s.ReuseActivity
):
    async with session.begin():
        source = await required(session, m.Activity, institution, source_id)
        await require_institution(session, actor, institution, "classroom:teach")
        if source.author_id != actor:
            raise HTTPException(404, "Activity unavailable")
        root_id = uuid.UUID(source.content.get(REUSE_ROOT, str(source.id)))
        # Serialize copies of the same activity, even if requested through a copy.
        root = await required(session, m.Activity, institution, root_id, lock=True)
        if root_id != source_id:
            await session.refresh(source, with_for_update=True)
        else:
            await session.refresh(source)
        targets = list(dict.fromkeys(data.group_ids))
        curricula = await repo.group_curricula(
            session, institution, [source.group_id, *targets]
        )
        context = curricula.get(source.group_id)
        if not context or context[1] is None:
            raise HTTPException(422, "Source activity has no academic grade")
        for target in targets:
            await group_access(session, actor, institution, target, write=True)
            if target == source.group_id or curricula.get(target) != context:
                raise HTTPException(
                    422, "Target must be another group of the same subject and grade"
                )

        materials = await session.scalars(
            select(m.Attachment.id).where(
                m.Attachment.institution_id == institution,
                m.Attachment.activity_id == source.id,
                m.Attachment.purpose == "material",
            )
        )
        content = {
            **s.ActivityIn.model_validate(activity_content(source)).model_dump(
                mode="json"
            ),
            REUSE_ROOT: str(root_id),
            REUSED_MATERIALS: list(
                dict.fromkeys(
                    [
                        *source.content.get(REUSED_MATERIALS, []),
                        *(str(material) for material in materials),
                    ]
                )
            ),
        }
        copies = []
        for target in targets:
            copy_id = (
                root_id
                if root.group_id == target
                else uuid.uuid5(root_id, f"activity-reuse:{target}")
            )
            item = await repo.scoped(session, m.Activity, institution, copy_id)
            if item is None:
                item = m.Activity(
                    id=copy_id,
                    institution_id=institution,
                    group_id=target,
                    author_id=actor,
                    content=content,
                )
                session.add(item)
                await session.flush()
                session.add(
                    m.ActivityRevision(
                        activity_id=copy_id, revision=1, content=content, actor_id=actor
                    )
                )
                audit(
                    session,
                    actor,
                    "activity.reused",
                    institution_id=institution,
                    target_id=copy_id,
                    reason=str(source_id),
                )
            copies.append(item)
    return copies


async def publish(session: AsyncSession, actor, institution, activity_id):
    async with session.begin():
        item = await required(session, m.Activity, institution, activity_id, lock=True)
        await group_access(session, actor, institution, item.group_id, write=True)
        if item.status != "draft":
            raise HTTPException(409, "Activity already published")
        await publish_draft(session, actor, institution, item)
    return item


async def publish_draft(session, actor, institution, item):
    data = s.ActivityIn.model_validate(activity_content(item))
    if data.closes_at <= now_utc():
        raise HTTPException(422, "Availability has already ended")
    if data.kind in ("quiz", "exam") and not data.questions:
        raise HTTPException(422, "An assessment needs questions")
    snapshots = []
    for entry in data.questions:
        q = await required(session, m.Question, institution, entry.question_id)
        if q.content["state"] != "approved":
            raise HTTPException(422, "Every question must be approved")
        snapshots.append(
            {"id": str(q.id), "points": str(entry.points), "content": q.content}
        )
    item.content = {**item.content, "snapshots": snapshots}
    item.status = "published"
    audit(
        session,
        actor,
        "activity.published",
        institution_id=institution,
        target_id=item.id,
    )


def activity_view(item, teacher: bool) -> dict:
    content = activity_content(item)
    if not teacher:
        content.pop("questions", None)
    return {
        "id": item.id,
        "group_id": item.group_id,
        "status": item.status,
        "revision": item.revision,
        "content": content,
    }


def visible_result_points(
    status: str, content: dict, grades: dict | None
) -> Decimal | None:
    if not grades:
        return None
    auto_visible = (
        status == "graded"
        and content.get("show_solutions_on_submit")
        and all(not grade["manual"] for grade in grades.values())
    )
    if status != "released" and not auto_visible:
        return None
    points = [grade["points"] for grade in grades.values()]
    if any(point is None for point in points):
        return None
    return sum((Decimal(point) for point in points), Decimal(0))


def finish(attempt, activity, timestamp):
    if attempt.status != "in_progress":
        return
    attempt.grades = {
        item["id"]: objective_grade(
            item["content"], attempt.answers.get(item["id"]), item["points"]
        )
        for item in activity.content["snapshots"]
    }
    attempt.status = (
        "submitted" if any(g["manual"] for g in attempt.grades.values()) else "graded"
    )
    attempt.submitted_at = timestamp
    attempt.revision += 1


def attempt_view(item, activity, *, teacher=False):
    solutions = None
    if item.status == "released" or (
        item.submitted_at is not None
        and activity.content.get("show_solutions_on_submit")
    ):
        solutions = {}
        for snapshot in activity.content["snapshots"]:
            question = snapshot["content"]
            if question["kind"] in ("single", "multiple"):
                expected = set(question["expected"])
                answers = [
                    option["text"]
                    for option in question["options"]
                    if option["id"] in expected
                ]
            elif question["kind"] == "matching":
                answers = [
                    f"{left} → {right}" for left, right in question["pairs"].items()
                ]
            elif question["kind"] == "short":
                answers = question["expected"]
            else:
                continue
            if answers:
                solutions[str(snapshot["id"])] = answers
    return {
        "id": item.id,
        "number": item.number,
        "status": item.status,
        "revision": item.revision,
        "server_time": now_utc(),
        "expires_at": item.expires_at,
        "answers": item.answers,
        "questions": attempt_questions(
            activity.content["snapshots"],
            item.id,
            shuffle_within_sections=activity.content.get("kind") == "quiz",
        ),
        "grades": item.grades if teacher or item.status == "released" else None,
        "solutions": solutions,
    }


async def start(session: AsyncSession, actor, institution, activity_id):
    async with session.begin():
        # The activity row serializes attempt creation, enforcing the limit even
        # when two tabs start concurrently. No external I/O occurs under this lock.
        activity = await required(
            session, m.Activity, institution, activity_id, lock=True
        )
        teacher = await group_access(session, actor, institution, activity.group_id)
        if teacher:
            raise HTTPException(403, "Teacher preview cannot create student attempts")
        if (
            activity.status != "published"
            or activity.content["kind"] not in ("exam", "quiz", "practice")
            or not activity.content.get("snapshots")
        ):
            raise HTTPException(409, "Assessment unavailable")
        attempts = await repo.attempts(session, activity_id, actor)
        timestamp = now_utc()
        for item in attempts:
            if item.status == "in_progress":
                if item.expires_at > timestamp:
                    return attempt_view(item, activity)
                finish(item, activity, timestamp)
        data = activity.content
        if len(attempts) >= data["max_attempts"]:
            return attempt_view(attempts[-1], activity)
        from datetime import datetime

        opens = datetime.fromisoformat(data["opens_at"])
        closes = datetime.fromisoformat(data["closes_at"])
        if not opens <= timestamp < closes:
            raise HTTPException(409, "Outside assessment window")
        item = m.Attempt(
            institution_id=institution,
            activity_id=activity_id,
            student_id=actor,
            number=len(attempts) + 1,
            expires_at=min(
                closes, timestamp + timedelta(minutes=data["duration_minutes"])
            ),
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "attempt.started",
            institution_id=institution,
            target_id=item.id,
        )
        return attempt_view(item, activity)


async def access_attempt(session, actor, institution, attempt_id, *, grading=False):
    item = await required(session, m.Attempt, institution, attempt_id, lock=True)
    activity = await required(session, m.Activity, institution, item.activity_id)
    teacher = await group_access(
        session, actor, institution, activity.group_id, write=grading
    )
    if not teacher and item.student_id != actor:
        raise HTTPException(404, "Attempt unavailable")
    if item.status == "in_progress" and item.expires_at <= now_utc():
        finish(item, activity, now_utc())
        audit(
            session,
            actor,
            "attempt.expired",
            institution_id=institution,
            target_id=item.id,
        )
    return item, activity, teacher


async def read_attempt(session: AsyncSession, actor, institution, attempt_id):
    async with session.begin():
        item, activity, teacher = await access_attempt(
            session, actor, institution, attempt_id
        )
        return attempt_view(item, activity, teacher=teacher)


async def save(
    session: AsyncSession,
    actor,
    institution,
    attempt_id,
    data: s.AnswersIn,
    *,
    submit=False,
):
    async with session.begin():
        item, activity, teacher = await access_attempt(
            session, actor, institution, attempt_id
        )
        if teacher or item.student_id != actor:
            raise HTTPException(403, "Student attempt owner required")
        if item.status != "in_progress":
            # Expired attempts are persisted as finished, never accept late answers.
            return attempt_view(item, activity)
        if item.revision != data.revision:
            raise HTTPException(409, "Stale autosave revision; reload the attempt")
        allowed = {q["id"] for q in activity.content["snapshots"]}
        if not set(data.answers).issubset(allowed) or len(str(data.answers)) > 150000:
            raise HTTPException(422, "Invalid answers")
        item.answers = data.answers
        item.revision += 1
        if submit:
            finish(item, activity, now_utc())
            audit(
                session,
                actor,
                "attempt.submitted",
                institution_id=institution,
                target_id=item.id,
            )
        return attempt_view(item, activity)


async def grade(session: AsyncSession, actor, institution, attempt_id, data: s.GradeIn):
    async with session.begin():
        item, activity, _ = await access_attempt(
            session, actor, institution, attempt_id, grading=True
        )
        if item.status in ("in_progress", "released") or item.revision != data.revision:
            raise HTTPException(
                409, "Attempt unavailable for grading or stale revision"
            )
        qid = str(data.question_id)
        maximum = next(
            (
                Decimal(q["points"])
                for q in activity.content["snapshots"]
                if q["id"] == qid
            ),
            None,
        )
        if maximum is None or data.points > maximum:
            raise HTTPException(422, "Score exceeds question points")
        previous = item.grades.get(qid)
        item.grades = {
            **item.grades,
            qid: {
                "points": str(data.points),
                "feedback": data.feedback,
                "manual": True,
            },
        }
        item.revision += 1
        if all(g["points"] is not None for g in item.grades.values()):
            item.status = "graded"
        audit(
            session,
            actor,
            "attempt.grade.changed",
            institution_id=institution,
            target_id=item.id,
            reason=f"question={qid}; previous={previous}; next={item.grades[qid]}",
        )
        return attempt_view(item, activity, teacher=True)


async def release(session: AsyncSession, actor, institution, attempt_id):
    async with session.begin():
        item, activity, _ = await access_attempt(
            session, actor, institution, attempt_id, grading=True
        )
        if item.status != "graded":
            raise HTTPException(409, "Complete grading before releasing results")
        item.status = "released"
        item.revision += 1
        audit(
            session,
            actor,
            "attempt.results.released",
            institution_id=institution,
            target_id=item.id,
        )
        return attempt_view(item, activity, teacher=True)


async def submit_work(
    session: AsyncSession, actor, institution, activity_id, data: s.SubmissionIn
):
    async with session.begin():
        activity = await required(
            session, m.Activity, institution, activity_id, lock=True
        )
        teacher = await group_access(session, actor, institution, activity.group_id)
        if activity.status != "published" or activity.content["kind"] in (
            "exam",
            "quiz",
            "material",
        ):
            raise HTTPException(409, "Activity does not accept submissions")
        from datetime import datetime

        opens = datetime.fromisoformat(activity.content["opens_at"])
        closes = datetime.fromisoformat(activity.content["closes_at"])
        if not opens <= now_utc() < closes or (
            data.mode == "in_person" and not teacher
        ):
            raise HTTPException(
                403, "Submission window or attendance permission denied"
            )
        users = set(data.teammates)
        if teacher:
            if not users:
                raise HTTPException(422, "Specify the students for in-person delivery")
        else:
            users.add(actor)
            if activity.content["submission_mode"] == "team":
                team_key = await session.scalar(
                    select(m.Participant.team_key)
                    .join(
                        InstitutionMembership,
                        InstitutionMembership.id == m.Participant.membership_id,
                    )
                    .where(
                        m.Participant.group_id == activity.group_id,
                        m.Participant.status == "active",
                        InstitutionMembership.user_id == actor,
                    )
                )
                if not team_key:
                    raise HTTPException(
                        422, "An administrator must assign a team first"
                    )
                roster = set(
                    (
                        await session.scalars(
                            select(InstitutionMembership.user_id)
                            .join(
                                m.Participant,
                                m.Participant.membership_id == InstitutionMembership.id,
                            )
                            .where(
                                m.Participant.group_id == activity.group_id,
                                m.Participant.team_key == team_key,
                                m.Participant.status == "active",
                                InstitutionMembership.status == "active",
                            )
                        )
                    ).all()
                )
                if data.teammates and users != roster:
                    raise HTTPException(
                        422, "Submission participants must match the assigned team"
                    )
                users = roster
        if activity.content["submission_mode"] == "individual" and len(users) != 1:
            raise HTTPException(422, "Individual submission required")
        for attachment_id in data.attachments:
            attachment = await required(
                session, m.Attachment, institution, attachment_id
            )
            if attachment.activity_id != activity_id or attachment.uploader_id != actor:
                raise HTTPException(422, "Submission attachment unavailable")
        for student in users:
            if await group_access(session, student, institution, activity.group_id):
                raise HTTPException(422, "Teacher cannot be a submission participant")
            existing = await session.scalar(
                select(m.Submission.id).where(
                    m.Submission.activity_id == activity_id,
                    m.Submission.owner_id == student,
                )
            )
            if existing:
                raise HTTPException(409, "A participant already submitted")
        team = sorted(str(user) for user in users)
        for student in users:
            session.add(
                m.Submission(
                    institution_id=institution,
                    activity_id=activity_id,
                    owner_id=student,
                    content={
                        "mode": data.mode,
                        "text": data.text,
                        "team": team,
                        "recorded_by": str(actor),
                        "attachments": [str(value) for value in data.attachments],
                    },
                )
            )
        await session.flush()
        audit(
            session,
            actor,
            "activity.submitted",
            institution_id=institution,
            target_id=activity_id,
        )
    return {"status": "submitted", "participants": team}


async def upload_attachment(
    session: AsyncSession, actor, institution, activity_id, name: str, payload: bytes
):
    from app.classroom import storage

    mime = storage.detect_type(payload)
    async with session.begin():
        activity = await required(
            session, m.Activity, institution, activity_id, lock=True
        )
        teacher = await group_access(session, actor, institution, activity.group_id)
        if (teacher and activity.status != "draft") or (
            not teacher and activity.status != "published"
        ):
            raise HTTPException(
                409, "Activity does not accept attachments in this state"
            )
        if teacher:
            await group_access(
                session, actor, institution, activity.group_id, write=True
            )
        else:
            from datetime import datetime

            if activity.content["kind"] not in ("assignment", "project") or not (
                datetime.fromisoformat(activity.content["opens_at"])
                <= now_utc()
                < datetime.fromisoformat(activity.content["closes_at"])
            ):
                raise HTTPException(409, "Activity does not accept student files now")
        from sqlalchemy import func

        count = await session.scalar(
            select(func.count())
            .select_from(m.Attachment)
            .where(
                m.Attachment.activity_id == activity_id,
                m.Attachment.uploader_id == actor,
            )
        )
        if count is not None and count >= 20:
            raise HTTPException(409, "Attachment limit reached")
        attachment_id = uuid.uuid4()
        key = f"{institution}/{activity_id}/{attachment_id}"
        await storage.upload(key, payload, mime)
        item = m.Attachment(
            id=attachment_id,
            institution_id=institution,
            activity_id=activity_id,
            uploader_id=actor,
            name=name,
            object_key=key,
            mime=mime,
            size=len(payload),
            purpose="material" if teacher else "submission",
        )
        session.add(item)
        await session.flush()
        audit(
            session,
            actor,
            "classroom.attachment.created",
            institution_id=institution,
            target_id=item.id,
        )
    return {"id": item.id, "name": item.name, "size": item.size}


async def attachment_list(
    session: AsyncSession, actor, institution, activity_id, *, attachment_id=None
):
    activity = await required(session, m.Activity, institution, activity_id)
    teacher = await group_access(session, actor, institution, activity.group_id)
    if not teacher and activity.status == "draft":
        raise HTTPException(404, "Activity unavailable")
    query = select(m.Attachment).where(
        m.Attachment.institution_id == institution,
        (m.Attachment.activity_id == activity_id)
        | (
            (m.Attachment.purpose == "material")
            & m.Attachment.id.in_(
                uuid.UUID(value) for value in activity.content.get(REUSED_MATERIALS, [])
            )
        ),
    )
    if attachment_id is not None:
        query = query.where(m.Attachment.id == attachment_id)
    if not teacher:
        query = query.where(
            (m.Attachment.uploader_id == actor) | (m.Attachment.purpose == "material")
        )
    rows = (await session.scalars(query.limit(100))).all()
    # Materials are teacher uploads; student uploads remain private until submission.
    if not teacher:
        return rows
    owners = {
        row.uploader_id
        for row in rows
        if row.uploader_id != actor and row.purpose != "material"
    }
    submitted = set()
    if owners:
        submissions = await session.execute(
            select(m.Submission.owner_id, m.Submission.content["attachments"]).where(
                m.Submission.institution_id == institution,
                m.Submission.activity_id == activity_id,
                m.Submission.owner_id.in_(owners),
            )
        )
        submitted = {
            (owner, item)
            for owner, attachments in submissions
            for item in (attachments or [])
        }
    return [
        row
        for row in rows
        if row.uploader_id == actor
        or row.purpose == "material"
        or (row.uploader_id, str(row.id)) in submitted
    ]


async def grade_submission(
    session: AsyncSession, actor, institution, submission_id, data: s.SubmissionGradeIn
):
    async with session.begin():
        item = await required(
            session, m.Submission, institution, submission_id, lock=True
        )
        activity = await required(session, m.Activity, institution, item.activity_id)
        await group_access(session, actor, institution, activity.group_id, write=True)
        if data.points > Decimal(activity.content["points"]):
            raise HTTPException(422, "Score exceeds activity points")
        old_grade = item.content.get("grade")
        item.content = {**item.content, "grade": data.model_dump(mode="json")}
        audit(
            session,
            actor,
            "submission.grade.changed",
            institution_id=institution,
            target_id=item.id,
            reason=f"previous={old_grade}; next={item.content['grade']}",
        )
    return {"status": "graded"}


def attempt_question_media(activity, question_id):
    snapshot = next(
        (
            question["content"]
            for question in activity.content["snapshots"]
            if question["id"] == str(question_id)
        ),
        {},
    )
    return snapshot, {entry["id"]: entry for entry in snapshot.get("media", [])}


async def authorize_attempt_visual_media(
    session: AsyncSession, actor, institution_id, attempt_id, question_id, media_ids
):
    from app.classroom import storage

    async with session.begin():
        attempt, activity, teacher = await access_attempt(
            session, actor, institution_id, attempt_id
        )
        if not teacher and attempt.status != "in_progress":
            raise HTTPException(409, "Attempt closed")
        snapshot, entries = attempt_question_media(activity, question_id)
        keys = {}
        for media_id in dict.fromkeys(media_ids):
            entry = entries.get(str(media_id))
            if not entry or entry["kind"] not in {"image", "video"}:
                raise HTTPException(404, "Question media unavailable")
            group = entry.get("group_id") or snapshot["media_group_id"]
            keys[str(media_id)] = (
                f"{institution_id}/{group}/questions/{entry['kind']}/{media_id}"
            )
    urls = await storage.signed_urls(list(keys.values()))
    return {
        "urls": {media_id: urls[key] for media_id, key in keys.items() if key in urls}
    }


async def authorize_attempt_media(
    session: AsyncSession,
    actor,
    institution_id,
    attempt_id,
    question_id,
    media_id,
    *,
    status_only=False,
    request_id: uuid.UUID | None = None,
):
    from sqlalchemy import func

    from app.classroom import storage
    from app.tenancy.models import AuditEvent

    async with session.begin():
        attempt, activity, teacher = await access_attempt(
            session, actor, institution_id, attempt_id
        )
        if not teacher and attempt.status != "in_progress":
            raise HTTPException(409, "Attempt closed")
        snapshot, entries = attempt_question_media(activity, question_id)
        media = entries.get(str(media_id))
        if not media:
            raise HTTPException(404, "Question media unavailable")
        remaining = None
        expires_in = 60
        if media["kind"] == "audio" and not teacher:
            reason = f"{question_id}/{media_id}"
            used = await session.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .filter_by(
                    institution_id=institution_id,
                    target_id=attempt.id,
                    actor_id=actor,
                    action="assessment.audio_play",
                    reason=reason,
                )
            )
            remaining = media["play_limit"] - used
            if status_only:
                return {"remaining": max(0, remaining)}
            event_id = (
                uuid.uuid5(attempt.id, f"{actor}/{reason}/{request_id}")
                if request_id
                else uuid.uuid4()
            )
            previous = await session.get(AuditEvent, event_id) if request_id else None
            if previous:
                expires_in = int(
                    (
                        previous.created_at + timedelta(seconds=60) - now_utc()
                    ).total_seconds()
                )
                if expires_in <= 0:
                    raise HTTPException(410, "Audio authorization expired")
            else:
                if remaining <= 0:
                    raise HTTPException(409, "Audio play limit reached")
                session.add(
                    AuditEvent(
                        id=event_id,
                        actor_id=actor,
                        action="assessment.audio_play",
                        institution_id=institution_id,
                        target_id=attempt.id,
                        reason=reason,
                    )
                )
                remaining -= 1
        if status_only:
            return {"remaining": None}
        media_group = media.get("group_id") or snapshot["media_group_id"]
        url = await storage.signed_url(
            f"{institution_id}/{media_group}/questions/{media['kind']}/{media_id}",
            expires_in=expires_in,
        )
        return {"url": url, "remaining": remaining}
