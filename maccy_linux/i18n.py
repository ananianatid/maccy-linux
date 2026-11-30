"""Minimal translation layer: English source strings, French catalogue."""
import locale
import os

FR = {
    "Search…": "Rechercher…",
    "Clear": "Effacer",
    "Clear all": "Tout effacer",
    "Preferences": "Préférences",
    "Quit": "Quitter",
    "No items yet. Copy something!": "Aucun élément. Copiez quelque chose !",
    "No matches": "Aucun résultat",
    "Image": "Image",
    "Copied %d times": "Copié %d fois",
    "First copied: %s": "Première copie : %s",
    "Last copied: %s": "Dernière copie : %s",
    "Shortcut: %s": "Raccourci : %s",
    "Clear history?": "Effacer l’historique ?",
    "Pinned items are kept.": "Les éléments épinglés sont conservés.",
    "This removes every item, including pinned ones.": "Cela supprime tous les éléments, y compris les épinglés.",
    "Cancel": "Annuler",
    "Automatic paste unavailable": "Collage automatique indisponible",
    "The item was copied. Install ydotool (see install.sh) to paste automatically.":
        "L’élément a été copié. Installez ydotool (voir install.sh) pour coller automatiquement.",
    "Copied": "Copié",
    "Open Maccy": "Ouvrir Maccy",
    "Preferences…": "Préférences…",
    "Show icon in top bar": "Afficher l’icône dans la barre du haut",
    "Requires the AppIndicator extension (enabled on Ubuntu).":
        "Nécessite l’extension AppIndicator (activée sur Ubuntu).",
    # Preferences
    "General": "Général",
    "Storage": "Stockage",
    "Appearance": "Apparence",
    "Ignore": "Ignorer",
    "Advanced": "Avancé",
    "Behavior": "Comportement",
    "Paste automatically": "Coller automatiquement",
    "Paste without formatting": "Coller sans formatage",
    "Alt+Enter inverts automatic paste, Shift+Enter inverts formatting.":
        "Alt+Entrée inverse le collage automatique, Maj+Entrée inverse le formatage.",
    "Notify on copy": "Notifier à chaque copie",
    "Search mode": "Mode de recherche",
    "Exact": "Exacte",
    "Fuzzy": "Approximative",
    "Regex": "Expressions régulières",
    "Mixed": "Mixte",
    "Global shortcut": "Raccourci global",
    "Open shortcut": "Raccourci d’ouverture",
    "Not set": "Non défini",
    "Set Shift+Super+C": "Définir Maj+Super+C",
    "Remove": "Supprimer",
    "Change it in GNOME Settings › Keyboard › Custom Shortcuts.":
        "Modifiable dans Paramètres GNOME › Clavier › Raccourcis personnalisés.",
    "Automatic paste": "Collage automatique",
    "ydotool is ready": "ydotool est prêt",
    "ydotool not found: items are only copied": "ydotool introuvable : les éléments sont seulement copiés",
    "Save": "Sauver",
    "Text": "Textes",
    "Images": "Images",
    "Files": "Fichiers",
    "History": "Historique",
    "Size": "Taille",
    "Number of items to keep in history.": "Nombre d’éléments à garder dans l’historique.",
    "Sort by": "Trier par",
    "Last copied": "Date de dernière copie",
    "First copied": "Date de première copie",
    "Number of copies": "Nombre de copies",
    "Pins": "Épingles",
    "Pin to": "Épingler à",
    "Top": "Haut",
    "Bottom": "Bas",
    "Highlight matches": "Format des termes trouvés",
    "Bold": "Gras",
    "Italic": "Italique",
    "Underline": "Souligner",
    "Color": "Couleur",
    "Show search field": "Afficher le champ de recherche",
    "Show footer": "Afficher le bas de l’application",
    "Show special symbols": "Afficher les symboles spéciaux",
    "Image height": "Hauteur de l’image",
    "Window width": "Largeur de la fenêtre",
    "Window height": "Hauteur de la fenêtre",
    "Capture": "Capture",
    "Pause capturing": "Suspendre la capture",
    "Ignore only next copy": "Ignorer seulement la prochaine copie",
    "Ignored text patterns": "Motifs de texte ignorés",
    "Copies whose text matches one of these regular expressions are not saved.":
        "Les copies dont le texte correspond à l’une de ces expressions régulières ne sont pas enregistrées.",
    "Ignored content types": "Types de contenu ignorés",
    "Copies offering one of these MIME types are not saved (password managers such as KeePassXC mark secrets with x-kde-passwordManagerHint).":
        "Les copies proposant l’un de ces types MIME ne sont pas enregistrées (les gestionnaires de mots de passe comme KeePassXC marquent les secrets avec x-kde-passwordManagerHint).",
    "Add": "Ajouter",
    "Clear history on quit": "Effacer l’historique en quittant",
    "Clear system clipboard with history": "Vider le presse-papiers système avec l’historique",
    "Keyboard": "Clavier",
    "Keyboard shortcuts in the popup": "Raccourcis clavier dans la fenêtre",
    "Enter: copy (and paste) · Ctrl+1…9: n-th item · Ctrl+letter: pinned item · Alt+P: pin · Alt+Delete: delete · Alt+Shift+↑/↓: move pin · Ctrl+Shift+Delete: clear · Ctrl+,: preferences · Esc: close":
        "Entrée : copier (et coller) · Ctrl+1…9 : n-ième élément · Ctrl+lettre : élément épinglé · Alt+P : épingler · Alt+Suppr : supprimer · Alt+Maj+↑/↓ : déplacer l’épingle · Ctrl+Maj+Suppr : effacer · Ctrl+, : préférences · Échap : fermer",
}


def _language():
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var)
        if value:
            return value.split(":")[0]
    return locale.getlocale()[0] or ""


CATALOGUE = FR if _language().startswith("fr") else {}


def _(text):
    return CATALOGUE.get(text, text)
