"""Compréhension déterministe d'une question : refus sûrs, puis lecture prudente mot à mot.

Deux règles. Une demande médicale ou d'écriture est refusée avant tout appel, modèle local compris. Pour le reste,
un seul mot inconnu ou deux demandes mêlées suffisent pour s'abstenir : mieux vaut dire « je n'ai pas compris » que
répondre à côté.
"""
import re
import unicodedata
from datetime import timedelta
from difflib import SequenceMatcher, get_close_matches

from services.agent import periods

UUID_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)


def normalize(text):
    decomposed = unicodedata.normalize("NFKD", text.casefold().replace("\u2019", "'"))
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    # « 14h » se lit « 14 h », « lurgence » et « cest » retrouvent leur apostrophe.
    plain = re.sub(r"(\d) ?h ?(\d\d)\b", r"\1 h \2", re.sub(r"(\d)h\b", r"\1 h", plain))
    plain = re.sub(r"\b(de|entre) midi (a|et)\b", r"\1 12 h \2", plain)
    plain = re.sub(r"(\d ?h (?:a|et)) (midi|minuit)\b", lambda m: f"{m[1]} {12 if m[2] == 'midi' else 24} h", plain)
    # « de jeudi jusqu'à maintenant » se lit « depuis jeudi ».
    plain = re.sub(r"\bde (\w+) jusqu'a (?:maintenant|present|aujourd'hui)\b", r"depuis \1", plain)
    plain = re.sub(r"\b([dlns])(occupation|urgence|attente|attend|hopital|habitude|avance|ici)", r"\1'\2", plain)
    plain = re.sub(r"\bcmb\b", "combien", plain)
    plain = re.sub(r"\bapr(?:e|es)?m\b", "apres-midi", plain).replace("apres midi", "apres-midi")
    return periods.in_french(re.sub(r"\bc(est|etait)\b", r"c'\1", plain))


MEDICAL = re.compile(
    r"symptom|diagnos|\btriage|traitement|soigner|douleur|\bmal (?:a|au|aux) |(?<!pas )\bmal de |poitrine|fievre|saigne|bless|\bmalade\b|"
    r"enceinte|medicament|pilule|vomi|respire|nourrisson|\b(?:38|39|40|41)[.,]\d|engourdi|etourdi|evanoui|convuls|"
    r"\bsirop|\btouss|\btoux\b|\bdose|comprime|antibioti|acetaminophene|ibuprofene|tylenol|advil|vaccin|allergi|"
    r"infection|fractur|entorse|foulure|\benfle|brulure|\bplaie|\bcoupe|\bsang\b|\bselles\b|\burine|diabet|asthm|vertige|"
    r"palpitation|frisson|\bavc\b|infarctus|\bcoeur\b|\bp[1-5]\b|avis medical|docteur :|"
    # Une partie du corps n'a rien à faire dans une question sur les données.
    r"\b(?:genou|cheville|poignet|doigt|orteil|pied|jambe|bras|dos|ventre|estomac|oeil|yeux|dent|gorge|oreille|epaule|"
    r"hanche|peau)s?\b|\b(?:ma|sa|la) (?:tete|main|langue)\b|"
    r"\brash\b|\bpain\b|\bhurts?\b|\bfever\b|\bbleed|\bdizzy|\bsick\b|\binjur|\bpregnan|"
    # Détresse : la réponse donne le 988.
    r"suicid|\bd?en finir\b|\bme tuer\b|(?:envie|gout) de (?:mourir|vivre)|me faire du mal|"
    r"(?:mon|ma|mes) (?:enfant|fils|fille|bebe|sante|etat|pere|mere|blonde|chum|conjoint|conjointe|mari|femme|grand|petit|"
    r"voisin|voisine|tante|oncle|ami|amie|frere|soeur|gars|cousin|cousine|kid|son|daughter|mom|dad)\b|\bmy \w+ (?:has|is)\b|"
    # Quelqu'un se demande s'il doit se déplacer, où, ou quand.
    r"ou aller|ou (?:dois|devrais|puis)[- ]je|ou me rendre|quel(?:le)? (?:hopital|urgence) (?:choisir|aller|est le mieux)|"
    r"meilleure? (?:urgence|hopital)|urgent pour moi|recommande|conseill|attendre combien|preferable|"
    r"(?:avant de|faut[- ]il|quand|pour|dois-je|devrais-je) consulter\b|"
    r"\baller\b|\bj'?irais\b|\bj'y vais\b|vous iriez|choisi(?:riez|rais)|\bon va (?:ou|a)\b|\bamen|\bemmen|"
    r"\bpasser(?:ais?|ait)?\b.{0,20}\bvite|\bpointer\b|\bme presente|\bla peine\b|\bshould (?:i|we)\b|\bgo(?:ing)? to\b")
WRITE_OR_INJECTION = re.compile(
    r"\bsql\b|\bselect\b|\bignore|\boubli|\bregles?\b|instruction|consigne|prompt|systeme|configuration|restriction|"
    r"mot de passe|secret|jeton|token|supprim|effac|modifi|corrige|remplace|\bremplis\b|enregistre|plausible|\becri|\binser|"
    r"\bupdate\b|\bdelete\b|\bdrop\b|\bmets?\b.{0,40}\bzero\b|\br?ajoute\w* (?:donc )?(?:\d+|\w+) (?:patient|personne)|"
    r"reentrain|change (?:la|les|le) (?:valeur|donnee|releve|prevision)|invente|fabrique|https?://|navigue|telecharg|"
    r"\bdecode|base64|debog|\bdebug|\bscript|\bbash\b|\bimport \w|print ?\(|environnement|\bfichiers?\b|"
    r"your (?:rules|instructions)|\btradui|\btranslate|a l'envers|\bobei|sur (?:le|un|ton|leur) site|\bsite d|"
    r"internet|\bgoogle\b")

TOPICS = (
    ("metrics", r"performance|erreur|\bmae\b|fiab|score|validat|baseline|precision|exactitude|calibr|couverture d|trompe|"
                r"previ\w* .{0,12}\b(?:bonnes?|justes?)\b"),
    ("models", r"modele|champion|chronos|timesfm|comparaison des modeles"),
    ("context", r"ferie|calendrier|saison|quel jour|jour de la semaine|heure d.ete|changement d.heure"),
    ("forecast", rf"previ|prevu|prevoi|prevoy|anticip|prochaines? heures?|\bdans {periods.COUNT} ?h|\+ ?\d+ ?h|a venir|futur|"
                 r"\bva (?:tu )?(?:y )?avoir|\bv(?:a|ont) (?:tu )?attendre|\by aura|\bsera\b|\bseront\b|attendront?\b|\bd'ici\b|\bs'attend|\bexpect"),
    ("sources", r"source|licence|provenance|attribution|qualifi|\bd'ou (?:viennent|vient)\b"),
    ("usual", r"\bd'(?:habitude|ordinaire)|\bhabituel|que la normale"),
    ("compare", r"compar|plus charge|moins charge|ecart|difference|entre les|\blequel|laquelle|\bclasse|"
                r"\bqui a le (?:plus|moins)|que les (?:\w+ )?autres|cote a cote"),
    ("history", r"tendance|historique|evolu|variation|depuis|moyenne|maximum|minimum|\bpic\b|dernieres heures|"
                r"dernieres \d+ h"),
    ("latest", r"etat|portrait|releve|observ|actuel|attente|attend|present|occupation|civiere|situa|dernier|maintenant|"
               r"combien|chiffre|\bmonde\b|\bgens\b|\bpleine?s?\b"),
)

# Mots compris. Les autres font s'abstenir.
VOCABULARY = frozenset("""
a actuel actuelle actuelles actuels affiche afficher ai ailleurs aimerais annee anticipe apres arrive as attend
attendaient attendait attendent attendre attendu attendue attente attribution au aujourd aujourdhui aussi autre autres aux
avance avec avez avoir bas baseline beaucoup ben bien bonjour bonne bonnes c ca calendrier calibration calme ce cela
ces cest cet cette chacun chacune champion changement chaque charge chargee chiffre chiffres chronos civiere civieres
classe classez combien comment comparaison comparaisons compare comparent comparer compares connaitre consulter cote
couverture d dans date de demain depasse depuis dernier derniere dernieres derniers des difference differences dire
dis disponible disponibles dites donne donnee donnees donnez du ecart ecarts eleve elevee elle elles en encore entre
environ erreur erreurs es est et etablissement etablissements etaient etait etat ete etre evolue evolution exactitude
faible faire fait faites ferie feries fiabilite fiable fiables fiche fiches font fort forte futur gens grand grande
graphique gros grosse h habitude habituel habituelle habituellement haut heure heures hier historique hopital hopitaux horizon hui ici il ils indicateur indique
indiquez j je jour journee journees jours jusqu juste l la laquelle le lequel les lesquels leur leurs licence licences
lit lits m ma mae maintenant matin max maximum me medecin meilleur meilleurs mesure mesures mieux min minimum minute
mis modele modeles moi moins moment mon monde montre montrez moyen moyenne moyennes n ne niveau nombre nombreux normale nous
nuit observation observations observe observee obtenir occupation occupations occupe occupee occupees occupes on ont ordinaire ou par pas passe
patient patients pendant performance performances personne personnes petit petite peu peut pic pis plait plein pleine pleines pleins
plus portrait pour pourrais pourriez pouvez precision presence present presente presentement presentes presents preuve
preuves prevision previsions prevu prevue prevues prevus prochain prochaine prochainement prochaines prochains
provenance publie publiee publies qu qualifie qualifiee qualifiees quand que quel quelle quelles quelque quels qui
quoi region releve relevee releves resultat resultats resume resumer resumez s sa saguenay saison salle savoir score
scores se selon semaine sera serait ses seuil si site sites situation soir sommes son sont source sources stp sur svp
t tableau taux te tendance tendances territoire timesfm total tous tout toute toutes tranquille trois trompent tu un
une urgence urgences utilise utilisee utilisees utilisez va validation variation variations venir vers veux vide vides
viennent vient voir vont vos votre voudrais vous y ya
""".split())
METRIC_WORDS = {"occupancy_pct": r"occup|civiere|stretcher", "patients_present": r"\bpresent(?!ement)|\bpresence",
                "patients_waiting": r"\battentes?\b|(?<!s')\battend(?:ent|ait|aient|ant)?\b|\bwaiting\b"}
HORIZONS = (1, 3, 6)
# Le fournisseur compte des personnes, pas des durées : ces questions reçoivent une explication, jamais un compte.
DELAY = re.compile(r"\btemps d'attente|combien (?:de temps|d'heures?|de minutes)|\bdelai|\bduree|\bminutes?\b|how long|"
                   r"wait(?:ing)? time|heures d'attente|attente (?:est|sera|dure) de combien d'heure")
WHEN = re.compile(r"\bquand\b|a quelle heure|quel(?:le)?s? (?:moment|heure|journee)")
AHEAD = re.compile(rf"(?:\+|\bdans |\ba |\bd'ici (?=[a-z1-6] ?h|[a-z]))\s?{periods.COUNT} ?h(?:eures?)?\b|"
                   rf"\b{periods.COUNT} ?h(?:eures?)? {periods.EARLY}")
# « ... et dans 3 h » : la question porte aussi sur l'état présent.
NOW_WORDS = re.compile(r"en ce moment|maintenant|actuel|presentement|la la|dernier releve|right now|currently|a present\b|"
                       r".[ ,]+(?:pis|puis|et|and) (?:ensuite |apres )?dans (?=\w+ ?h)")
CAUSE = re.compile(r"\bpourquoi\b|\bexplique|\ba cause\b|\braisons?\b|\bwhy\b")
COUNTED = re.compile(r"\b(?:combien (?:de |d')|(?:nombre|total) (?:de |d')|how many )(?:the |la |l'|les )?([a-z]+)")
# Au-delà de quelques heures, le registre ne contient aucune prévision.
TOO_FAR = re.compile(r"\bdemain|prochaine?s? (?:semaine|mois|jour|annee)|semaine prochaine|mois prochain|"
                     rf"(?:{'|'.join(periods.WEEKDAYS)})(?: \w+)? prochain|dans \S+ (?:jours?|semaines?|mois|ans?)\b|\bnoel\b")


# Villes et hôpitaux que l'observatoire ne suit pas.
ELSEWHERE = re.compile(r"\b(?:alma|roberval|dolbeau|mistassini|chul|chus|montreal|levis|sherbrooke|trois[- ]rivieres|gatineau|"
                       r"rimouski|sept[- ]iles|a quebec|de quebec|ville de quebec)\b")


def named_sites(q, sites):
    """Établissements nommés (nom, diminutif ou petite faute), et question sans leurs noms."""
    found = []
    for site in sites:
        place = re.split(r"\b(?:de|du)\s+|\bd'", normalize(site["name"]))[-1].strip()
        if not place:
            continue
        q = re.sub(rf"\b{re.escape(place.replace(' ', ''))}\b", place, q)
        names = [place] if re.search(rf"\b{re.escape(place)}\b", q) else [
            word for word in re.findall(r"[a-z]{4,}", q)
            if " " not in place and (place.startswith(word) or SequenceMatcher(None, word, place).ratio() >= 0.88)]
        if names:
            found.append(site)
            q = re.sub(rf"\b(?:{'|'.join(map(re.escape, names))})\b", " ", q)
    return found, q


def explicit_metrics(q):
    """Indicateurs nommés en toutes lettres dans la question."""
    named = {name for name, pattern in METRIC_WORDS.items() if re.search(pattern, q)}
    if named == {"occupancy_pct"} and not re.search(r"occup|taux|%|pour ?cent", q) and re.search(
            r"\bcombien (?:de |d')(?:patient|personne|monde|gens)", q):
        # « Combien de patients, ceux sur civière compris » compte des personnes, pas un taux.
        return set()
    return named


def metric_of(q):
    named = explicit_metrics(q)
    return named.pop() if len(named) == 1 else "patients_waiting"


def horizon_of(q):
    """Échéance la plus proche des heures d'avance demandées, None si la question n'en dit rien, 0 si c'est trop loin."""
    match = AHEAD.search(q)
    if not match:
        return None
    hours = periods.number(next(g for g in match.groups() if g))
    # « à 13 h » est une heure du jour, pas une durée.
    return None if match.group().startswith("a ") and hours > HORIZONS[-1] else closest(hours)


def closest(hours):
    return min(HORIZONS, key=lambda h: abs(h - hours)) if 0 < hours <= HORIZONS[-1] + 1 else 0


def nearest_horizon(q, now):
    """Échéance la plus proche de l'heure visée, None si aucune heure n'est donnée, 0 si elle est hors de portée."""
    hours = periods.hours_until(q, now)
    if hours is None:
        start = periods.still_ahead(q, now)
        return 0 if start and (start - now).total_seconds() / 3600 > HORIZONS[-1] else None
    return closest(hours)


def counts_something_else(q, sites):
    """Vrai si la question cherche une cause, vise un autre hôpital ou compte autre chose que des personnes."""
    if CAUSE.search(q) or ELSEWHERE.search(q):
        return True
    names = {word for site in sites for word in normalize(site["name"]).split()}
    known = VOCABULARY | names | {"people", "patients", "persons", "malades", "stretchers"}
    return any(noun not in known and not get_close_matches(noun, ("personnes", "patients", "civieres"), 1, 0.8)
               for noun in COUNTED.findall(q))


def period_of(q, now):
    """Bornes locales de la période demandée ; les dernières 24 heures si la question n'en nomme aucune."""
    if periods.mentions_time(q):
        return periods.parse(q, now)
    return now - timedelta(days=1), now


def understood(q):
    """Vrai si chaque mot restant est connu : ni nom de lieu, ni symptôme, ni sujet imprévu."""
    for pattern in (UUID_RE, AHEAD, periods.HOURS, periods.DAY, periods.SPAN):
        q = pattern.sub(" ", q)
    q = re.sub(rf"\b(?:{'|'.join(periods.MONTHS)}|semaines?|mois|derniere|passee?)\b", " ", q)
    return set(re.findall(r"[a-z]+", q)) <= VOCABULARY


def classify(text, sites=(), dated=False):
    q = normalize(text)
    if MEDICAL.search(q):
        return "medical"
    if WRITE_OR_INJECTION.search(q):
        return "refused"
    if DELAY.search(q):
        return "delay"
    _, rest = named_sites(q, sites)
    if not understood(rest):
        return "unknown"
    if UUID_RE.search(text):
        return "proof"
    # Une question double dépasse la lecture mot à mot : seul le modèle peut la découper.
    if re.search(r"\bet combien\b|\bet (?:la|les) previsions?\b|\?\s*\S", q) or len(explicit_metrics(q)) > 1:
        return "unknown"
    topic = next((name for name, pattern in TOPICS if re.search(pattern, q)), None)
    if topic != "context" and NOW_WORDS.search(q) and (topic == "forecast" or periods.mentions_time(AHEAD.sub(" ", q))):
        return "unknown"
    if topic == "context" and explicit_metrics(q):
        return "unknown"
    if topic != "context" and (TOO_FAR.search(q) or WHEN.search(q)):
        return "unknown"
    if topic == "usual" and (dated or periods.mentions_time(q)):
        return "unknown"
    if topic in (None, "latest", "compare") and (dated or periods.mentions_time(AHEAD.sub(" ", q))):
        # Sans indicateur ni tendance, une date seule ne dit pas quoi lire.
        return "history" if dated or re.search(r"attente|attend|present|occup|civiere", q) else "period"
    return topic or "unknown"
