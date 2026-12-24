"""Réglages du rapport propres à un marché : rien ici ne suppose un produit ou un pays."""
from pydantic import BaseModel, Field, field_validator


class Feature(BaseModel):
    """Caractéristique comparée entre les produits, retrouvée par le début du nom de la mesure."""
    label: str = Field(min_length=1, max_length=40)  # « Autonomie »
    metric: str = Field(min_length=1, max_length=80)  # « autonomie » reconnaît « Autonomie WLTP mixte »
    unit: str = Field(default="", max_length=30)  # vide : toutes les unités
    price_ratio: bool = False  # ajoute une colonne « prix par unité »
    not_comparable: str = Field(default="", max_length=40)  # mesure contenant ce mot : montrée, mais jamais comparée


class CustomerTopic(BaseModel):
    """Préoccupation des clients, repérée par le début des mots dans les titres."""
    name: str = Field(min_length=1, max_length=40)
    words: list[str] = Field(min_length=1, max_length=20)

    @field_validator("words", mode="before")
    @classmethod
    def without_blanks(cls, words):
        return [w.strip() for w in words if w.strip()] if isinstance(words, list) else words


class ReportSettings(BaseModel):
    features: list[Feature] = Field(default_factory=list, max_length=6)  # vide : choisies d'après les faits
    sales_metric: str = Field(default="Ventes", min_length=1, max_length=80)
    customer_topics: list[CustomerTopic] = Field(default_factory=list, max_length=12)
    missing_data: list[str] = Field(default_factory=list, max_length=10)  # données cherchées sans succès
    limits: list[str] = Field(default_factory=list, max_length=10)

    @field_validator("missing_data", "limits", mode="before")
    @classmethod
    def no_blank_lines(cls, lines):
        return [line.strip() for line in lines if line.strip()] if isinstance(lines, list) else lines
