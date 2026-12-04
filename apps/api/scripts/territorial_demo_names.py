"""Public center names used as references by the synthetic territorial pilot."""

# The stable pilot codes predate these display labels.
CENTERS = {
    "CENTRAL": ("Cartago", "San Luis Gonzaga", "Carlos Joaquín Peralta Echeverría"),
    "NORTE": ("San Carlos", "Liceo de San Carlos", "Aristides Romaín"),
    "SUR": ("Liberia", "Liceo Laboratorio de Liberia", "Alba Ocampo Alvarado"),
    "CARIBE": ("Limón", "Colegio de Limón", "Atilia Mata Freses"),
    "PACIFICO": ("Puntarenas", "Liceo de Chacarita", "Arturo Torres Martínez"),
}

PROFILES = {
    "authority-a": "Adriana Vargas Mora",
    "authority-b": "Daniel Solano Vega",
    "director": "Mariana Jiménez Rojas",
    "administrator": "Gabriela Méndez Castro",
    "administrator-b": "Natalia Hernández Soto",
    "teacher": "Diego Chaves Araya",
    "teacher-b": "Laura Méndez Salas",
}

FIRST = (
    "Sofía",
    "Mateo",
    "Camila",
    "Sebastián",
    "Valeria",
    "Daniela",
    "Emilio",
    "Lucía",
    "Julián",
    "Isabella",
    "Gabriel",
    "Ana",
    "Andrés",
    "María",
    "Pablo",
    "Gabriela",
    "Samuel",
    "Jimena",
    "Nicolás",
    "Paula",
)
LAST = (
    "Quesada",
    "Mora",
    "Vargas",
    "Rojas",
    "Solano",
    "Castro",
    "Ureña",
    "Salas",
    "Jiménez",
    "Araya",
)
SECOND = ("Vega", "Soto", "Chaves", "Alfaro", "Montero", "León", "Gómez")


def student_name(index: int) -> str:
    return f"{FIRST[index % len(FIRST)]} {LAST[index // len(FIRST) % len(LAST)]} {SECOND[index // (len(FIRST) * len(LAST)) % len(SECOND)]}"


def center_name(suffix: str, school: bool) -> str:
    _, college_name, school_name = CENTERS[suffix]
    return "DEMO 2026 " + (
        "Escuela · " + school_name if school else "Colegio · " + college_name
    )


def staff_aliases(suffix: str, school: bool) -> tuple[str, str]:
    if suffix == "CENTRAL":
        return (
            ("director-cartago-escuela", "administrator-b")
            if school
            else ("director", "administrator")
        )
    region = {
        "NORTE": "san-carlos",
        "SUR": "liberia",
        "CARIBE": "limon",
        "PACIFICO": "puntarenas",
    }[suffix]
    key = f"{region}-{'escuela' if school else 'colegio'}"
    return f"director-{key}", f"administrator-{key}"
