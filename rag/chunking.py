import re
import unicodedata


def tokens(text):
    normalized = unicodedata.normalize("NFKD", text.casefold())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    return re.findall(r"[a-z0-9]+", normalized)


def concept_chunk(path, raw, sources):
    heading, metadata, body = raw.strip().split("\n", 2)
    if not heading.startswith("# "):
        raise ValueError(f"Titre manquant dans {path}")
    fields = dict(field.split("=", 1) for field in metadata.split(" | "))
    sections = {}
    for section in re.split(r"^## ", body, flags=re.M)[1:]:
        name, _, content = section.partition("\n")
        sections[name.strip()] = " ".join(content.split())
    expected = ("Définition", "Application", "Limites", "Erreur fréquente", "Exemple")
    if any(not sections.get(section) for section in expected):
        raise ValueError(f"Fiche incomplète : {path}")
    return {
        "id": path.stem, "title": heading[2:], "category": path.parent.name,
        "level": fields["niveau"], "keywords": fields["mots"],
        "text": "\n".join(f"{section} · {sections[section]}" for section in expected),
        "references": [sources[key] for key in fields["sources"].split(",")],
    }
