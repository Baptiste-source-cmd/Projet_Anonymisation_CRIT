import xml.etree.ElementTree as ET
from gliner2 import AutoExtractor
from gliner2.training.data import InputExample, TrainingDataset
from gliner2.training.trainer import ExtractorTrainer, TrainingConfig
import os

path = "E:/CEM/CORPUS-CEM-TXM/maraton" 

#reprendre les descripteurs de ton script initial
descriptions = {"personne": "Références à des personnes physiques, nommées ou non : prénoms, noms de famille, surnoms, pseudonymes, pronoms personnels (je, tu, il, elle, lui), termes de parenté (mon frère, son père), désignations individuelles ou collectives de personnes (ses étudiants, des femmes, mon chéri). Inclure les expressions qui désignent une personne même sans nom propre.",
                "organisation": "Noms et désignations d'organismes publics ou privés, entreprises, universités, laboratoires, instituts, administrations, départements universitaires, associations et collectifs. Inclure les sigles comme INRS et les noms d'organisations écrits sans majuscule.",
                "ville": "Noms propres de villes, communes et villages lorsqu'ils désignent des localités géographiques. Inclure Paris, Montréal, Besançon et Tunis. Exclure les établissements et organisations. Québec désigne ici la province et non la ville.",
                "pays": "Noms propres de pays et d'États souverains : France, Tunisie, Colombie, Allemagne. Exclure les nationalités, les gentilés et les provinces. Québec n'est pas un pays.",
                "lieu": "Noms et désignations de lieux géographiques autres que les villes et les pays : régions, provinces, quartiers, départements, rues, villages et sites géographiques. Inclure Québec lorsqu'il désigne la province, ainsi que les références à des lieux comme le village, la rue ou le centre. Exclure les organisations.",
                "origine": "Expressions désignant l'origine, l'appartenance ou l'identité géographique, nationale, culturelle, ethnique ou religieuse des personnes. Inclure les gentilés et les adjectifs de nationalité comme tunisien, colombien et allemand, ainsi que les appartenances culturelles ou religieuses lorsqu'elles caractérisent une personne. Exclure les noms de pays utilisés comme lieux.",
                "formation": "Noms et désignations de diplômes, cursus, formations universitaires, niveaux et statuts d'études : doctorat, master, licence, DEA, maîtrise, thèse, post-doc, doctorant et étudiant. Inclure les formes abrégées ou orales comme doc et post doc. Exclure les professions qui ne désignent pas un parcours d'études.",
                "métier": "Noms et désignations de professions, métiers, fonctions et postes professionnels : chercheur, professeur, militant, responsable de département, head of department. Inclure les formes familières ou abrégées comme prof. Exclure les diplômes et les niveaux d'études.",
                "âge": "Expressions indiquant explicitement l'âge d'une personne, en chiffres ou en lettres. Inclure les constructions comme 25 ans ou vingt-cinq ans lorsqu'elles désignent un âge. Exclure les durées et les périodes qui ne correspondent pas à l'âge d'une personne.",
                "date": "Dates et expressions temporelles : jours, mois, années, saisons, dates calendaires, périodes relatives et durées. Inclure mai, août, janvier, année dernière, cet été, il y a deux ans, un an et demi, quelques jours et fin août. Exclure les âges des personnes."}

exemples = []

#parcourir les fichiers d'annotations manuelles
for doc in os.listdir(path):
    if doc.endswith(".txt"):
        fichier = os.path.join(path, doc)
        print(doc)
        with open(fichier, "r", encoding="utf-8") as f:
            numero_ligne = 0 ##comptage lignes pour débuggage
            for ligne in f:
                numero_ligne += 1
                if not ligne.strip():
                    continue

                #lecture du XML : reconnaissance des ouvertures et fermetures des balises : https://stackoverflow.com/questions/8111556/using-pythons-xml-etree-to-find-element-start-and-end-character-offsets
                lecteur = ET.XMLPullParser(events=("start", "end")) #https://docs.python.org/3/library/xml.etree.elementtree.html#xml.etree.ElementTree.XMLPullParser
                ligne = ligne.rstrip("\n")
                try:
                    lecteur.feed(f"<u>{ligne}</u>")
                    lecteur.close()
                except ET.ParseError as erreur: # absolument nécessaire pour souligner les erreurs d'annotations
                    print(f"ligne: {numero_ligne}")
                    print(f"Contenu: {ligne}")
                    raise
                texte = ""
                entites = {}
                balises = []

                #parcours de toutes les balises de l'intervention
                for event, element in lecteur.read_events():
                    if event == "start": #si event est le début d'une nouvelle balise
                        balises.append((element.tag, len(texte))) #enregistre son nom et sa position de début
                        texte += element.text or "" #ajoute le texte situé après l'ouverture de la balise

                    else: #si une balise se ferme
                        cat, debut = balises.pop() #récupère le nom et le début de la balise puis la supprime de balises
                        if cat != "u": #pour toute balise qui n'est pas <u>
                            if cat not in entites: #pour toute balise qui n'est pas dans entités
                                entites[cat] = [] #crée une liste pour cette catégorie
                                
                            #enregistrement de l'entité et de ses positions #Source : https://github.com/fastino-ai/GLiNER2/blob/main/tutorial/8-train_data.md
                            if texte[debut:]:
                                entites[cat].append(texte[debut:])
                        texte += element.tail or "" #ajoute le texte après la balise fermante

                #création d'un exemple GLiNER2 avec les annotations manuelles #Source : https://github.com/fastino-ai/GLiNER2/blob/main/tutorial/9-training.md
                exemples.append(InputExample(text=texte, entities=entites, entity_descriptions=descriptions))

#vérification et séparation du corpus #Source : https://github.com/fastino-ai/GLiNER2/blob/main/tutorial/9-training.md
dataset = TrainingDataset(exemples)
dataset.validate(raise_on_error=True)
dataset.print_stats()
train, validation, test = dataset.split(train_ratio=0.8, val_ratio=0.1, test_ratio=0.1, shuffle=True, seed=42)
test.save("test.jsonl") #pour la comparaison F1

#fine-tuning du modèle https://github.com/fastino-ai/GLiNER2/blob/main/README.md https://github.com/fastino-ai/GLiNER2/blob/main/tutorial/9-training.md
model = AutoExtractor.from_pretrained("fastino/gliner2.5-base-v1")
processor = model.processor ## https://github.com/fastino-ai/GLiNER2/blob/main/tutorial/9-training.md
for numero, exemple in enumerate(exemples):
    bad = processor.find_unalignable_entities(exemple.text, exemple.entities)
    if bad:
        print(f"Exemple {numero} : {exemple.text}")
        print(f"Entités problématiques : {bad}")
        raise SystemExit
config = TrainingConfig(output_dir="./modele_finetune", num_epochs=3, batch_size=2, num_workers=0, pin_memory=False)
trainer = ExtractorTrainer(model, config)
trainer.train(train_data=train, eval_data=validation)