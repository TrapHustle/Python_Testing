import json
import time

from flask import Flask, flash, redirect, render_template, request, session, url_for

# Cache simple pour les performances
_CLUBS_CACHE = None
_COMPETITIONS_CACHE = None
_LAST_LOAD_TIME = None
CACHE_DURATION = 30  # seconds


def loadClubs():
    global _CLUBS_CACHE, _LAST_LOAD_TIME
    current_time = time.time()

    if _CLUBS_CACHE is None or (
        _LAST_LOAD_TIME and (current_time - _LAST_LOAD_TIME) > CACHE_DURATION
    ):
        with open("clubs.json") as c:
            _CLUBS_CACHE = json.load(c)["clubs"]
            _LAST_LOAD_TIME = current_time
    return _CLUBS_CACHE


def loadCompetitions():
    global _COMPETITIONS_CACHE, _LAST_LOAD_TIME
    current_time = time.time()

    if _COMPETITIONS_CACHE is None or (
        _LAST_LOAD_TIME and (current_time - _LAST_LOAD_TIME) > CACHE_DURATION
    ):
        with open("competitions.json") as comps:
            _COMPETITIONS_CACHE = json.load(comps)["competitions"]
            _LAST_LOAD_TIME = current_time
    return _COMPETITIONS_CACHE


def save_clubs():
    """Sauvegarde les clubs dans le fichier JSON"""
    try:
        with open("clubs.json", "w") as f:
            json.dump({"clubs": clubs}, f, indent=4)
        return True
    except Exception as e:
        print(f"Erreur sauvegarde clubs: {e}")
        return False


def save_competitions():
    """Sauvegarde les compétitions dans le fichier JSON"""
    try:
        with open("competitions.json", "w") as f:
            json.dump({"competitions": competitions}, f, indent=4)
        return True
    except Exception as e:
        print(f"Erreur sauvegarde compétitions: {e}")
        return False


def login_required(f):
    """Décorateur pour protéger les routes nécessitant une connexion"""
    from functools import wraps

    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "club_email" not in session:
            flash("Veuillez vous connecter pour accéder à cette page")
            return redirect(url_for("index"))
        return f(*args, **kwargs)

    return decorated_function


app = Flask(__name__)
app.secret_key = "something_special"  # Clé plus sécurisée en production

# Chargement initial
competitions = loadCompetitions()
clubs = loadClubs()


@app.route("/")
def index():
    # Si déjà connecté, rediriger vers le summary
    if "club_email" in session:
        club = next(
            (club for club in clubs if club["email"] == session["club_email"]), None
        )
        if club:
            return render_template("welcome.html", club=club, competitions=competitions)
    return render_template("index.html")


@app.route("/showSummary", methods=["POST"])
def showSummary():
    start_time = time.time()
    club = next(
        (club for club in clubs if club["email"] == request.form["email"]), None
    )
    if not club:
        return "Error: Club not found", 404

    # Créer la session
    session["club_email"] = club["email"]
    session["club_name"] = club["name"]

    # Vérification performance < 5 secondes
    load_time = time.time() - start_time
    if load_time > 5:
        app.logger.warning(f"Chargement des compétitions trop long: {load_time:.2f}s")

    return render_template("welcome.html", club=club, competitions=competitions)


@app.route("/book/<competition>/<club>")
@login_required
def book(competition, club):
    try:
        print(f"DEBUG: book() appelé - competition: '{competition}', club: '{club}'")
        print(f"DEBUG: session club_name: '{session.get('club_name')}'")

        # Vérification de sécurité
        if session.get("club_name") != club:
            flash(
                "Accès non autorisé : vous ne pouvez réserver que pour votre propre club"
            )
            return redirect(url_for("showSummary"))

        # Recherche du club
        foundClub = next((c for c in clubs if c["name"] == club), None)
        if not foundClub:
            flash(f"Erreur : Club '{club}' non trouvé")
            print(f"DEBUG: Club non trouvé dans la liste")
            print(f"DEBUG: Clubs disponibles: {[c['name'] for c in clubs]}")
            return redirect(url_for("showSummary"))

        # Recherche de la compétition
        foundCompetition = next(
            (c for c in competitions if c["name"] == competition), None
        )
        if not foundCompetition:
            flash(f"Erreur : Compétition '{competition}' non trouvée")
            print(f"DEBUG: Competition non trouvée dans la liste")
            print(
                f"DEBUG: Competitions disponibles: {[c['name'] for c in competitions]}"
            )
            return redirect(url_for("showSummary"))

        # Vérification des places disponibles
        if int(foundCompetition["numberOfPlaces"]) <= 0:
            flash("Cette compétition est complète")
            return render_template(
                "welcome.html", club=foundClub, competitions=competitions
            )

        print(f"DEBUG: Redirection vers booking.html réussie")
        return render_template(
            "booking.html", club=foundClub, competition=foundCompetition
        )

    except Exception as e:
        print(f"ERROR in book(): {str(e)}")
        flash(f"Erreur technique : {str(e)}")
        return redirect(url_for("showSummary"))


@app.route("/points")
def pointsDisplay():
    """Affiche le tableau public des points de tous les clubs - Lecture seule, pas de connexion requise"""
    try:
        start_time = time.time()

        # Trier les clubs par points décroissants
        sorted_clubs = sorted(clubs, key=lambda x: int(x["points"]), reverse=True)

        # Vérification performance < 5 secondes
        load_time = time.time() - start_time
        if load_time > 5:
            app.logger.warning(
                f"Chargement du tableau des points trop long: {load_time:.2f}s"
            )

        return render_template("points.html", clubs=sorted_clubs)
    except Exception as e:
        flash("Erreur lors du chargement du tableau des points")
        return render_template("points.html", clubs=clubs)


@app.route("/logout")
def logout():
    """Déconnexion et suppression de la session"""
    session.clear()
    flash("Vous avez été déconnecté avec succès")
    return redirect(url_for("index"))
