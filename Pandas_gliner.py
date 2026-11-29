#création d'un path et sortie avec os
import os 
import pandas as pd
from gliner2 import AutoExtractor
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import RecognizerResult
path = "E:/CEM/CORPUS-CEM-TXM"
## modèle : python -m pip install "gliner2[local]"
model = AutoExtractor.from_pretrained("fastino/gliner2.5-multi-v1")
anonymizer = AnonymizerEngine()

print(os.getcwd())

# parcourir la liste des tsv 
for doc in os.listdir(path):
    if doc.endswith(".tsv"):
        fichier = os.path.join(path, doc)
        print(doc)
        df = pd.read_csv(fichier, sep="\t", dtype=str, keep_default_na=False)
        df.head()
        sortie = os.path.join(path, f"résultats/{doc.replace(".tsv","")}")
        os.makedirs(sortie, exist_ok=True)
        #préparation colonne vide pour xmliser gliner
        df["annoté"] = df["forme"]
        texte_xmlisé = []
         
        # reconstitution phrase + doc
        resultats = []
        mot = df["index_u"].unique()  # permet d'extraire les doublons
        interventions = []
        texte_document = ""

        for numero in mot: #compte l'ensemble de l'index (à quelle séquence de <u> ils appartiennent), et chaque valeur ne peut apparaître qu'une seule fois : c'est pratique parce que les données sont coupées par mots, ça évite de répéter mon comptage
            comptage_phrase = df[df["index_u"] == numero]
            mots = comptage_phrase["forme"]
            texte =" ".join(mots)
            if interventions:
                texte_document += "\n"
            debut = len(texte_document)
            texte_document += texte
            fin = len(texte_document)
            interventions.append((numero, debut, fin))
            
          # extraction données par gliner  
        resultat = model.extract_entities_long(texte_document,
                {"personne": "Références à des personnes physiques, nommées ou non : prénoms, noms de famille, surnoms, pseudonymes, pronoms personnels (je, tu, il, elle, lui), termes de parenté (mon frère, son père), désignations individuelles ou collectives de personnes (ses étudiants, des femmes, mon chéri). Inclure les expressions qui désignent une personne même sans nom propre.",
                "organisation": "Noms et désignations d'organismes publics ou privés, entreprises, universités, laboratoires, instituts, administrations, départements universitaires, associations et collectifs. Inclure les sigles comme INRS et les noms d'organisations écrits sans majuscule.",
                "ville": "Noms propres de villes, communes et villages lorsqu'ils désignent des localités géographiques. Inclure Paris, Montréal, Besançon et Tunis. Exclure les établissements et organisations. Québec désigne ici la province et non la ville.",
                "pays": "Noms propres de pays et d'États souverains : France, Tunisie, Colombie, Allemagne. Exclure les nationalités, les gentilés et les provinces. Québec n'est pas un pays.",
                "lieu": "Noms et désignations de lieux géographiques autres que les villes et les pays : régions, provinces, quartiers, départements, rues, villages et sites géographiques. Inclure Québec lorsqu'il désigne la province, ainsi que les références à des lieux comme le village, la rue ou le centre. Exclure les organisations.",
                "origine": "Expressions désignant l'origine, l'appartenance ou l'identité géographique, nationale, culturelle, ethnique ou religieuse des personnes. Inclure les gentilés et les adjectifs de nationalité comme tunisien, colombien et allemand, ainsi que les appartenances culturelles ou religieuses lorsqu'elles caractérisent une personne. Exclure les noms de pays utilisés comme lieux.",
                "formation": "Noms et désignations de diplômes, cursus, formations universitaires, niveaux et statuts d'études : doctorat, master, licence, DEA, maîtrise, thèse, post-doc, doctorant et étudiant. Inclure les formes abrégées ou orales comme doc et post doc. Exclure les professions qui ne désignent pas un parcours d'études.",
                "métier": "Noms et désignations de professions, métiers, fonctions et postes professionnels : chercheur, professeur, militant, responsable de département, head of department. Inclure les formes familières ou abrégées comme prof. Exclure les diplômes et les niveaux d'études.",
                "âge": "Expressions indiquant explicitement l'âge d'une personne, en chiffres ou en lettres. Inclure les constructions comme 25 ans ou vingt-cinq ans lorsqu'elles désignent un âge. Exclure les durées et les périodes qui ne correspondent pas à l'âge d'une personne.",
                "date": "Dates et expressions temporelles : jours, mois, années, saisons, dates calendaires, périodes relatives et durées. Inclure mai, août, janvier, année dernière, cet été, il y a deux ans, un an et demi, quelques jours et fin août. Exclure les âges des personnes."},
            include_confidence=True,
            include_spans=True,
            chunk_size=384,
            chunk_overlap=64,
            overlap_policy="allow",)
        print(texte_document)
        print(resultat)
        resultats.append(f"{texte_document}\n{resultat}\n")

                # anonymisation avec presidio
        # anonymisation avec presidio

        analyzer_results = []
        for cat, entites in resultat["entities"].items():
            for entite in entites:
                # exclusions initiales
                exclusions = {
                    "euh", "heu", "hum", "hm", "ben", "bah",
                    "je", "j'", "tu", "t'", "il", "elle",
                    "on", "nous", "vous", "ils", "elles",
                    "me", "m'", "te", "se", "moi", "toi"
                }
                if entite["text"].casefold() in exclusions:
                    continue
                start = entite["start"]
                end = entite["end"]
                if texte_document[start:end] != entite["text"]:
                    raise ValueError(f"Erreur d'offset : {entite}")
                analyzer_results.append(
                    RecognizerResult(
                        entity_type=cat.upper(),
                        start=start,
                        end=end,
                        score=entite["confidence"]
                    )
                )

#annotation xml 
        for numero, debut, fin in interventions:
            comptage_phrase = df[df["index_u"] == numero]
            mots = comptage_phrase["forme"]
            texte =" ".join(mots)
            texte_annoté = texte ##je reprends mon texte pour éviter de casser gliner qui utilise la variable texte
            positions = [] ## j'ai besoin de savoir où commence mes éléments à annoter et j'utilise donc include_spans (qui me permet de savoir quand entité démarre dans la phrase) et je l'introduit dans positions

            for cat, entités in resultat["entities"].items(): #exemple gliner : {'entities': {'person': [{'text': 'magistère', 'confidence': 0.7929778099060059, 'start': 10, 'end': 19}], 'location': []}}
                    for entité in entités:
                        if debut <= entité["start"] and entité["end"] <= fin:
                            start = entité["start"] - debut
                            end = entité["end"] - debut

                            if entité["text"].lower() in ["euh", "heu", "hum", "hm", "ben", "bah"]:
                                continue
                            balise = ET.Element(cat) ## https://docs.python.org/3/library/xml.etree.elementtree.html#building-xml-documents
                            balise.text = entité["text"] ## avec include_spans, entities devient un dictionnaire et plus un tuple, il faut que j'annote uniquement "text"
                            xml = ET.tostring(balise, encoding="unicode") ##permet de transformer les balises elementTree en string manipulables
                            positions.append((start, end, xml))# Source - https://stackoverflow.com/a/6304835  
                    
            texte_annoté = ""
            limite = len(texte)
            for start, end, xml in sorted(positions, reverse=True):
                if 0 <= start < end <= limite:
                    texte_annoté = xml + escape(texte[end:limite]) + texte_annoté
                    limite = start
            texte_annoté = escape(texte[:limite]) + texte_annoté
            ET.fromstring(f"<u>{texte_annoté}</u>")
                
            df.loc[mots.index, "annoté"] = texte_annoté.split(" ")
            locuteur = comptage_phrase["who"].iloc[0]
            texte_xmlisé.append(f"{locuteur} : {texte_annoté}")

        # soretie du document
        gliner_brute = os.path.join(sortie, doc.replace(".tsv", "_NER.txt"))
        nouveau_xmlisé = os.path.join(sortie, doc.replace(".tsv", "_annoté.txt"))
        nouveau_tsv = os.path.join(sortie, doc.replace(".tsv", "modifié.tsv"))
        nouveau_anonyme = os.path.join(sortie,doc.replace(".tsv", "_anonymise.txt"))

        with open(nouveau_xmlisé, "w", encoding="utf-8") as f:
            f.write("\n".join(texte_xmlisé))
        with open (gliner_brute, "w", encoding="utf-8") as f:
            f.write("\n".join(resultats))
        with open (nouveau_tsv, "w", encoding="utf-8") as f:
            f.write(df.to_csv(sep="\t"))
        with open(nouveau_anonyme, "w", encoding="utf-8") as f:
            f.write(texte_anonymise)
        break