"""Regles metier independantes de Flask."""


def normalize_title(title: str) -> str:
    title = title.strip()
    if not 1 <= len(title) <= 120:
        raise ValueError("Le titre doit contenir entre 1 et 120 caractères.")
    return title
