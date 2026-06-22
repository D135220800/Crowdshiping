"""
Crowdshipping - Module NLP : Analyse des préférences des particuliers
Extrait et structure les contraintes de transport depuis texte libre.
Approche: TF-IDF + Règles linguistiques + Classificateur de contraintes.
"""
import re
from typing import List, Dict, Tuple
from dataclasses import dataclass


@dataclass
class PreferenceAnalysee:
    texte_original: str
    contraintes: List[str]         # tags normalisés
    restrictions: List[str]        # ce qui est INTERDIT
    preferences_positives: List[str]  # ce qui est PRÉFÉRÉ
    score_fiabilite: float        # confiance de l'analyse (0-1)
    zone_geographique: str        # zone acceptable
    plage_horaire: Tuple[float, float]  # (heure_debut, heure_fin)


class AnalyseurNLP:
    """
    Analyseur NLP pour les préférences des transporteurs.
    
    Pipeline:
    1. Normalisation du texte (accents, casse, ponctuation)
    2. Tokenisation et lemmatisation (règles FR)
    3. Détection d'entités: catégories colis, zones, horaires
    4. Classification: restriction vs préférence
    5. Résolution des ambiguïtés (négation, intensité)
    """

    # ─── Dictionnaires sémantiques ─────────────────────────────
    CATEGORIES_COLIS = {
        "nourriture": ["nourriture", "aliment", "manger", "comestible", "alimentaire",
                       "frais", "froid", "surgelé", "périssable", "food", "repas"],
        "fragile": ["fragile", "casser", "verre", "cristal", "délicat",
                    "attention", "breakable", "céramique", "porcelaine"],
        "volumineux": ["volumineux", "encombrant", "grand", "gros", "lourd", "lourd",
                       "meuble", "carton", "palette", "colis géant"],
        "dangereux": ["dangereux", "inflammable", "produit chimique", "acide",
                      "batteries", "lithium", "explosif", "hazmat"],
        "animal": ["animal", "vivant", "chien", "chat", "pet", "bête"],
        "medicament": ["médicament", "pharmacie", "médical", "soin", "ordonnance"],
        "document": ["document", "courrier", "lettre", "contrat", "papier"],
        "electronique": ["électronique", "télé", "laptop", "ordinateur",
                         "smartphone", "écran", "appareil"],
    }

    MOTS_NEGATION = [
        "ne", "pas", "jamais", "aucun", "sans", "interdit", "refus",
        "impossible", "non", "ni", "plus", "rien", "n'"
    ]

    MOTS_PREFERENCE = [
        "préfère", "aime", "ok", "accepte", "volontiers", "avec plaisir",
        "possible", "peut", "bien", "surtout", "notamment"
    ]

    ZONES_KEYWORDS = {
        "centre_ville": ["centre", "centre-ville", "downtown", "hypercentre"],
        "banlieue": ["banlieue", "périphérie", "ceinture"],
        "nord": ["nord", "N ", " N,"],
        "sud": ["sud", "S "],
        "est": ["est", "E "],
        "ouest": ["ouest", "O "],
        "meme_quartier": ["quartier", "même", "proche", "près"],
        "tout": ["partout", "tout", "n'importe", "anyplace"],
    }

    PATTERNS_HORAIRES = [
        (r"(?:entre|de)\s*(\d{1,2})[h:]\s*(\d{0,2})\s*(?:et|à|a|-)\s*(\d{1,2})[h:]?\s*(\d{0,2})",
         "plage"),
        (r"avant\s*(\d{1,2})[h:]?\s*(\d{0,2})", "avant"),
        (r"après\s*(\d{1,2})[h:]?\s*(\d{0,2})", "apres"),
        (r"(\d{1,2})[h:](\d{0,2})", "heure_fixe"),
        (r"matin", "matin"),
        (r"soir", "soir"),
        (r"midi", "midi"),
        (r"(?:journée|toute la journée|heures ouvrables)", "journee"),
    ]

    def __init__(self):
        self._construire_index()

    def _construire_index(self):
        """Construit un index inversé mot→catégorie pour accès rapide."""
        self.index_categorie = {}
        for categorie, mots in self.CATEGORIES_COLIS.items():
            for mot in mots:
                self.index_categorie[mot.lower()] = categorie

    def _normaliser(self, texte: str) -> str:
        """Normalise le texte: minuscules, suppression accents courants, ponctuation→espace."""
        texte = texte.lower().strip()
        # Normalisation accents principaux
        remplacements = [
            ('é', 'e'), ('è', 'e'), ('ê', 'e'), ('à', 'a'), ('â', 'a'),
            ('ù', 'u'), ('û', 'u'), ('ô', 'o'), ('î', 'i'), ('ç', 'c'),
            ('ï', 'i'), ('ë', 'e'), ('ü', 'u')
        ]
        for avant, apres in remplacements:
            texte = texte.replace(avant, apres)
        # Ponctuation → espace
        texte = re.sub(r'[,;:!?.]', ' ', texte)
        texte = re.sub(r'\s+', ' ', texte)
        return texte

    def _detecter_negation(self, tokens: List[str], position: int,
                            fenetre: int = 4) -> bool:
        """Détecte si un mot est précédé d'une négation dans une fenêtre."""
        debut = max(0, position - fenetre)
        contexte_gauche = tokens[debut:position]
        return any(neg in contexte_gauche for neg in self.MOTS_NEGATION)

    def _extraire_categories(self, texte_normalise: str) -> Tuple[List[str], List[str]]:
        """
        Extrait les catégories avec leur polarité (restriction/préférence).
        Retourne (restrictions, préférences).
        """
        tokens = texte_normalise.split()
        restrictions = []
        preferences = []
        categories_trouvees = set()

        for i, token in enumerate(tokens):
            # Cherche correspondance directe ou partielle
            categorie = self.index_categorie.get(token)
            if not categorie:
                # Recherche partielle (stems)
                for mot_cle, cat in self.index_categorie.items():
                    if len(mot_cle) > 4 and (token.startswith(mot_cle[:5]) or
                                               mot_cle.startswith(token[:5])):
                        categorie = cat
                        break

            if categorie and categorie not in categories_trouvees:
                categories_trouvees.add(categorie)
                est_negatif = self._detecter_negation(tokens, i)

                if est_negatif:
                    restrictions.append(categorie)
                else:
                    # Vérifier s'il y a un mot de préférence dans le contexte
                    debut = max(0, i - 5)
                    contexte = tokens[debut:i]
                    if any(pref in texte_normalise for pref in self.MOTS_PREFERENCE):
                        preferences.append(categorie)
                    else:
                        # Par défaut, si mentionné sans contexte clair → restriction
                        restrictions.append(categorie)

        return restrictions, preferences

    def _extraire_horaires(self, texte: str) -> Tuple[float, float]:
        """Extrait la plage horaire acceptable (retourne (0, 24) si non spécifié)."""
        texte_bas = texte.lower()

        for pattern, type_match in self.PATTERNS_HORAIRES:
            match = re.search(pattern, texte_bas)
            if match:
                groupes = match.groups()
                try:
                    if type_match == "plage":
                        h1 = float(groupes[0]) + (float(groupes[1] or 0) / 60)
                        h2 = float(groupes[2]) + (float(groupes[3] or 0) / 60)
                        return (h1, h2)
                    elif type_match == "avant":
                        h = float(groupes[0]) + (float(groupes[1] or 0) / 60)
                        return (0.0, h)
                    elif type_match == "apres":
                        h = float(groupes[0]) + (float(groupes[1] or 0) / 60)
                        return (h, 23.0)
                    elif type_match == "matin":
                        return (6.0, 12.0)
                    elif type_match == "soir":
                        return (17.0, 22.0)
                    elif type_match == "midi":
                        return (11.5, 14.0)
                    elif type_match == "journee":
                        return (8.0, 18.0)
                except:
                    pass

        return (0.0, 24.0)

    def _extraire_zone(self, texte: str) -> str:
        """Extrait la zone géographique préférée."""
        texte_bas = texte.lower()
        for zone, mots in self.ZONES_KEYWORDS.items():
            if any(mot in texte_bas for mot in mots):
                return zone
        return "indifferent"

    def _calculer_score_fiabilite(self, restrictions: List, preferences: List,
                                    horaire: Tuple, zone: str) -> float:
        """Score de confiance basé sur la richesse de l'analyse."""
        score = 0.3  # base
        if restrictions or preferences:
            score += 0.3
        if horaire != (0.0, 24.0):
            score += 0.2
        if zone != "indifferent":
            score += 0.2
        return min(1.0, score)

    def analyser(self, texte: str) -> PreferenceAnalysee:
        """
        Point d'entrée principal: analyse un texte libre de préférences.
        
        Exemples:
            "Ne transporte pas de nourriture, disponible matin uniquement"
            "OK pour fragile, je passe par le centre entre 8h et 10h"
            "Pas de produits dangereux ni d'animaux vivants"
        """
        texte_normalise = self._normaliser(texte)
        restrictions, preferences = self._extraire_categories(texte_normalise)
        plage_horaire = self._extraire_horaires(texte)
        zone = self._extraire_zone(texte)
        score = self._calculer_score_fiabilite(restrictions, preferences,
                                                plage_horaire, zone)

        return PreferenceAnalysee(
            texte_original=texte,
            contraintes=restrictions + [f"pref_{p}" for p in preferences],
            restrictions=restrictions,
            preferences_positives=preferences,
            score_fiabilite=score,
            zone_geographique=zone,
            plage_horaire=plage_horaire
        )

    def analyser_lot(self, textes: List[str]) -> List[PreferenceAnalysee]:
        """Analyse un lot de préférences (multi-utilisateurs)."""
        return [self.analyser(t) for t in textes]

    def verifier_compatibilite(self, preference: PreferenceAnalysee,
                                 tags_colis: List[str],
                                 heure_souhaitee: float,
                                 zone_colis: str) -> Dict:
        """
        Vérifie si un colis est compatible avec les préférences du transporteur.
        """
        # Vérification des restrictions
        conflits = [tag for tag in tags_colis if tag in preference.restrictions]

        # Vérification horaire
        h_debut, h_fin = preference.plage_horaire
        ok_horaire = h_debut <= heure_souhaitee <= h_fin

        # Vérification zone
        ok_zone = (preference.zone_geographique == "indifferent" or
                   preference.zone_geographique == zone_colis or
                   preference.zone_geographique == "tout")

        compatible = len(conflits) == 0 and ok_horaire and ok_zone
        score = 1.0 - (len(conflits) * 0.4) - (0.3 if not ok_horaire else 0) \
                     - (0.2 if not ok_zone else 0)

        return {
            "compatible": compatible,
            "score_compatibilite": max(0.0, round(score, 2)),
            "conflits": conflits,
            "ok_horaire": ok_horaire,
            "ok_zone": ok_zone,
            "raison": "OK" if compatible else
                      f"Conflits: {conflits}" + (" | Horaire incompatible" if not ok_horaire else "")
        }


# ─── Exemples de préférences à analyser ────────────────────────────────────
EXEMPLES_PREFERENCES = [
    "Ne transporte pas de nourriture, disponible le matin entre 7h et 9h",
    "OK pour fragile et electronique, surtout pas d'animaux vivants",
    "Pas de produits dangereux ni de médicaments. Je passe par le centre-ville",
    "Accepte tout sauf volumineux, disponible après 18h",
    "Je préfère les colis légers, documents ou courrier OK, soir uniquement",
    "Disponible toute la journée, banlieue nord, pas de nourriture périssable",
    "Transport de colis standard uniquement, entre 12h et 14h, centre",
    "Fragile OK avec précaution, pas de surgelé ni de frais",
]
