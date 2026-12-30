# ScreenExplorer (Explorateur d'écran), pour NVDA

Une extension NVDA pour parcourir avec les flèches les éléments visibles d'une application, même peu accessible, et cliquer dessus. Les zones vides sont sautées.

Par Exatropic.

## Télécharger

[Télécharger l'extension : screenExplorer.nvda-addon](https://github.com/exatropix/ScreenExplorer/releases/latest/download/screenExplorer.nvda-addon)

Il faut NVDA 2026.1 ou plus récent. Ouvrez le fichier téléchargé, acceptez l'installation, puis le redémarrage de NVDA.

## Utilisation

1. Dans l'application voulue, appuyez sur NVDA+Maj+Entrée. NVDA annonce le nombre d'éléments trouvés, puis l'élément de départ.
2. Déplacez-vous avec les flèches.
3. Appuyez sur Espace pour cliquer, ou sur Entrée pour un clic droit. L'exploration se ferme et l'application retrouve ses touches.

Si vous relancez l'exploration dans la même fenêtre, elle reprend à l'endroit du dernier clic.

## Touches pendant l'exploration

- Flèches : élément voisin dans cette direction.
- Espace, ou NVDA+Entrée : clic gauche, puis sortie de l'exploration. Si l'élément ne semble pas cliquable, NVDA le dit ; un double appui rapide clique quand même.
- Entrée, ou NVDA+Plus du pavé numérique : clic droit, puis sortie de l'exploration.
- Une lettre ou un chiffre : élément suivant dont le nom commence ainsi. Maj+lettre : élément précédent. Les accents ne comptent pas.
- F7 : liste de tous les éléments, avec un filtre. De là, vous pouvez aller à un élément ou cliquer dessus.
- Contrôle+flèche bas : quitter la fenêtre pour explorer le reste de l'écran (barre des tâches, bureau, autres fenêtres visibles). NVDA annonce la fenêtre où vous arrivez.
- Contrôle+flèche haut : revenir dans la fenêtre de départ, à l'endroit où vous l'aviez quittée.
- Page suivante et Page précédente : élément suivant ou précédent, dans l'ordre de lecture.
- Début et Fin : premier et dernier élément.
- F5 : analyser à nouveau la fenêtre.
- Maj+F5 : ajouter les textes lus par la reconnaissance de texte de Windows.
- Échap : quitter.

Les deux touches Entrée conviennent, la principale et celle du pavé numérique.

## Ordinateurs portables sans pavé numérique

- Aucun pavé numérique n'est nécessaire : NVDA+Maj+Entrée active l'exploration, Espace fait le clic gauche et Entrée le clic droit.
- La touche NVDA est Inser ou, si vous l'avez cochée dans les paramètres Clavier de NVDA, Verr Maj.
- Sur beaucoup de portables, les touches F5 et F7 demandent d'appuyer aussi sur Fn, et Début, Fin, Page suivante et Page précédente s'obtiennent avec Fn et une flèche.

## Explorer autour de la fenêtre

Explorer autour ne change pas la fenêtre active : si vous quittez avec Échap, vous êtes de retour dans la fenêtre de départ. Les fenêtres entièrement recouvertes ne sont pas proposées.

## Applications très peu accessibles

Quand l'application fournit moins de cinq éléments nommés, la reconnaissance de texte de Windows se lance automatiquement. Les textes trouvés deviennent cliquables, ou servent de nom aux boutons sans étiquette.

## Mises à jour

Une fois par jour, l'extension demande à GitHub s'il existe une version plus récente et vous propose de l'installer. Rien n'est installé sans votre accord. Pour vérifier vous-même : menu NVDA, Outils, « Explorateur d'écran : rechercher une mise à jour ».

## Ancien nom

Jusqu'à la version 1.1.0, l'extension s'appelait « Explorateur d'écran aux flèches » (ecranFleches). ScreenExplorer la remplace et la retire automatiquement à l'installation.

## Limites

- La reconnaissance de texte ne fonctionne pas quand le rideau d'écran est actif, et ne reconnaît pas les icônes sans texte.
- Pendant l'exploration, les flèches et les lettres n'agissent plus sur l'application et ne déplacent pas le curseur dans les champs de texte.
- Quand un menu est ouvert, les flèches y fonctionnent normalement.

## English

ScreenExplorer is an NVDA add-on that lets you move between the visible elements of any application with the arrow keys, even when it is poorly accessible, and click them. NVDA 2026.1 or later is required. The interface is in French for now.

NVDA+Shift+Enter starts exploring. Arrow keys move, Space left-clicks, Enter right-clicks, a letter jumps to the next element starting with it, F7 lists all elements, Control+Down Arrow explores the rest of the screen, Control+Up Arrow returns to the window, and Escape quits.
## Code source

L'extension est écrite en Python. Son code est dans le fichier `.nvda-addon`, qui est une archive zip.
