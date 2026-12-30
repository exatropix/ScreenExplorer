# ScreenExplorer (Explorateur d'écran), pour NVDA

Cette extension parcourt les éléments visibles d'une application selon leur position à l'écran, en sautant les zones vides.

Par Exatropic.

[Read this page in English](README.md)

## Télécharger

[Télécharger l'extension : screenExplorer.nvda-addon](https://github.com/exatropix/ScreenExplorer/releases/latest/download/screenExplorer.nvda-addon)

Il faut NVDA 2026.1 ou plus récent. Ouvrez le fichier téléchargé, acceptez l'installation, puis le redémarrage de NVDA.

## Tutoriel : vos premiers pas

Ce tutoriel dure quelques minutes. Il se fait avec la Calculatrice de Windows, où l'on ne risque rien. Ensuite, tout fonctionne de la même façon dans vos autres applications.

### Étape 1 : commencer l'exploration

1. Ouvrez le menu Démarrer, tapez « calculatrice », puis appuyez sur Entrée.
2. Appuyez sur NVDA+Maj+Entrée.
3. NVDA dit « Exploration de l'écran, analyse », puis le nombre d'éléments trouvés, puis l'élément où vous êtes.

### Étape 2 : se déplacer

1. Appuyez sur les quatre flèches. Vous passez d'un élément à son voisin, comme si vous promeniez un doigt sur l'écran. Les espaces vides sont sautés.
2. Quand il n'y a plus rien dans une direction, NVDA annonce le bord : « Haut », « Bas », « Bord gauche » ou « Bord droit ».
3. Pour ne rien manquer, utilisez Page suivante : tous les éléments défilent un par un.

### Étape 3 : cliquer

1. Allez sur le bouton « Cinq ». Pour aller plus vite, tapez la lettre C jusqu'à l'entendre.
2. Appuyez sur Espace. NVDA dit « Clic » : le bouton est pressé et l'exploration se ferme.
3. Appuyez à nouveau sur NVDA+Maj+Entrée : vous reprenez là où vous aviez cliqué.

Pour un clic droit, appuyez sur Entrée à la place d'Espace.

### Étape 4 : choisir dans la liste

1. Pendant l'exploration, appuyez sur F7. Tous les éléments apparaissent dans une liste.
2. Appuyez sur Tab pour aller au champ « Filtrer », puis tapez quelques lettres, par exemple « sept ». La liste ne garde que ce qui correspond.
3. Appuyez sur Entrée pour aller à l'élément, puis sur Espace pour cliquer. Les boutons « Clic gauche » et « Clic droit » de la liste cliquent directement.

### Étape 5 : sortir de la fenêtre

1. Pendant l'exploration, appuyez sur Contrôle+flèche bas. Vous explorez alors le reste de l'écran : barre des tâches, bureau, autres fenêtres visibles.
2. Appuyez sur Contrôle+flèche haut pour revenir dans la fenêtre.
3. Appuyez sur Échap pour quitter l'exploration.

### Si quelque chose ne va pas

- Le contenu de la fenêtre a changé : appuyez sur F5 pour analyser à nouveau.
- Il manque des éléments : appuyez sur Maj+F5 pour ajouter les textes lus à l'image.
- NVDA dit « Non cliquable » : appuyez deux fois rapidement sur Espace pour cliquer quand même.
- Vous ne pouvez plus écrire : l'exploration est encore active. Appuyez sur Échap.

## Activer et quitter

Dans l'application voulue, appuyez sur NVDA+Maj+Entrée (touche Entrée principale ou du pavé numérique). NVDA annonce le nombre d'éléments trouvés, puis l'élément de départ.

Échap, ou le même raccourci, quitte l'exploration. Elle s'arrête aussi quand vous passez à une autre application.

Ce raccourci se modifie dans le menu NVDA, Préférences, Gestes de commandes, catégorie « Explorateur d'écran ».

## Touches pendant l'exploration

Ces touches sont les mêmes sur un ordinateur portable. Quand le pavé numérique est cité, une autre touche fait la même chose.

- Flèches : élément voisin dans cette direction. Le bord est annoncé quand il n'y a plus rien.
- Espace, ou NVDA+Entrée : clic gauche, puis sortie de l'exploration. Si l'élément ne semble pas cliquable, NVDA le dit ; un double appui rapide clique quand même.
- Entrée, ou NVDA+Plus du pavé numérique : clic droit, puis sortie de l'exploration.
- Une lettre ou un chiffre : élément suivant dont le nom commence ainsi. Maj+lettre : élément précédent. Les accents ne comptent pas.
- F7 : liste de tous les éléments, zone par zone (par exemple la barre latérale, puis le texte), avec un filtre. De là, vous pouvez aller à un élément ou cliquer dessus.
- Contrôle+flèche bas : quitter la fenêtre pour explorer le reste de l'écran (barre des tâches, bureau, autres fenêtres visibles). NVDA annonce la fenêtre où vous arrivez.
- Contrôle+flèche haut : revenir dans la fenêtre de départ, à l'endroit où vous l'aviez quittée.
- Page suivante et Page précédente : élément suivant ou précédent, dans l'ordre de lecture. Aucun élément n'est oublié ainsi.
- Début et Fin : premier et dernier élément.
- F5 : analyser à nouveau la fenêtre.
- Maj+F5 : ajouter les textes lus par la reconnaissance de texte de Windows.
- Échap : quitter.

## Ordinateurs portables sans pavé numérique

- Aucun pavé numérique n'est nécessaire : NVDA+Maj+Entrée active l'exploration, Espace fait le clic gauche et Entrée le clic droit.
- La touche NVDA est Inser ou, si vous l'avez cochée dans les paramètres Clavier de NVDA, Verr Maj.
- Sur beaucoup de portables, les touches F5 et F7 demandent d'appuyer aussi sur Fn, et Début, Fin, Page suivante et Page précédente s'obtiennent avec Fn et une flèche.

## Explorer autour de la fenêtre

Explorer autour ne change pas la fenêtre active : si vous quittez avec Échap, vous êtes de retour dans la fenêtre de départ. Les fenêtres entièrement recouvertes ne sont pas proposées.

## Applications très peu accessibles

Quand l'application fournit moins de cinq éléments nommés, la reconnaissance de texte de Windows est lancée automatiquement. Les textes trouvés deviennent des éléments cliquables, ou servent de nom aux boutons sans étiquette.

Elle ne fonctionne pas quand le rideau d'écran est actif, et ne reconnaît pas les icônes sans texte.

## Mises à jour

Une fois par jour, l'extension demande à GitHub s'il existe une version plus récente et vous propose de l'installer. Rien n'est installé sans votre accord. Pour vérifier vous-même : menu NVDA, Outils, « Explorateur d'écran : rechercher une mise à jour ».

Si vous avez installé l'extension depuis l'Add-on Store de NVDA, c'est lui qui la met à jour : cette vérification et cet élément de menu sont absents.

## À savoir

- Pendant l'exploration, les lettres n'écrivent plus et les flèches ne déplacent plus le curseur dans les champs de texte : quittez-la avant de modifier un texte.
- Quand un menu est ouvert, les flèches y fonctionnent normalement.

## Licence

Copyright (C) 2026 Exatropic. Cette extension est un logiciel libre, distribué sous la licence publique générale GNU (GPL), version 2, sans aucune garantie. Le texte complet se trouve dans le fichier COPYING.txt.

## Ancien nom

Jusqu'à la version 1.1.0, l'extension s'appelait « Explorateur d'écran aux flèches » (ecranFleches). ScreenExplorer la remplace et la retire automatiquement à l'installation.

## Code source

Le code source est dans le dossier `addon`. `python build.py` compile les traductions et crée le fichier `.nvda-addon`.
