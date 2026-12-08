from sqlalchemy import func, literal_column


def contains_ignoring_accents(column, search: str):
    accents = "[\\u0300-\\u036f]"
    escaped = (
        search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    )
    normalized_column = func.regexp_replace(
        func.normalize(column, literal_column("NFD")), accents, "", "g"
    )
    normalized_pattern = func.regexp_replace(
        func.normalize(f"%{escaped}%", literal_column("NFD")), accents, "", "g"
    )
    return normalized_column.ilike(normalized_pattern, escape="\\")
