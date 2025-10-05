import json
import time
from flask import Flask, render_template, request, redirect, flash, url_for

# Cache simple pour les performances
_CLUBS_CACHE = None
_COMPETITIONS_CACHE = None
_LAST_LOAD_TIME = None
CACHE_DURATION = 30  # seconds

def loadClubs():
    global _CLUBS_CACHE, _LAST_LOAD_TIME
    current_time = time.time()
    
    if _CLUBS_CACHE is None or (_LAST_LOAD_TIME and (current_time - _LAST_LOAD_TIME) > CACHE_DURATION):
        with open('clubs.json') as c:
            _CLUBS_CACHE = json.load(c)['clubs']
            _LAST_LOAD_TIME = current_time
    return _CLUBS_CACHE

def loadCompetitions():
    global _COMPETITIONS_CACHE, _LAST_LOAD_TIME
    current_time = time.time()
    
    if _COMPETITIONS_CACHE is None or (_LAST_LOAD_TIME and (current_time - _LAST_LOAD_TIME) > CACHE_DURATION):
        with open('competitions.json') as comps:
            _COMPETITIONS_CACHE = json.load(comps)['competitions']
            _LAST_LOAD_TIME = current_time
    return _COMPETITIONS_CACHE

def save_clubs():
    """Sauvegarde les clubs dans le fichier JSON"""
    try:
        with open('clubs.json', 'w') as f:
            json.dump({'clubs': clubs}, f, indent=4)
        return True
    except Exception as e:
        print(f"Erreur sauvegarde clubs: {e}")
        return False

def save_competitions():
    """Sauvegarde les compétitions dans le fichier JSON"""
    try:
        with open('competitions.json', 'w') as f:
            json.dump({'competitions': competitions}, f, indent=4)
        return True
    except Exception as e:
        print(f"Erreur sauvegarde compétitions: {e}")
        return False

app = Flask(__name__)
app.secret_key = 'something_special'

# Chargement initial
competitions = loadCompetitions()
clubs = loadClubs()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/showSummary', methods=['POST'])
def showSummary():
    start_time = time.time()
    club = next((club for club in clubs if club['email'] == request.form['email']), None)
    if not club:
        return "Error: Club not found", 404 
    
    # Vérification performance < 5 secondes
    load_time = time.time() - start_time
    if load_time > 5:
        app.logger.warning(f"Chargement des compétitions trop long: {load_time:.2f}s")
    
    return render_template('welcome.html', club=club, competitions=competitions)

@app.route('/book/<competition>/<club>')
def book(competition, club):
    try:
        foundClub = next(c for c in clubs if c['name'] == club)
        foundCompetition = next(c for c in competitions if c['name'] == competition)
        
        if foundClub and foundCompetition:
            return render_template('booking.html', club=foundClub, competition=foundCompetition)
        else:
            flash("Erreur : Club ou compétition non trouvé")
            return render_template('welcome.html', club=club, competitions=competitions)
            
    except StopIteration:
        flash("Erreur : Club ou compétition non trouvé")
        return render_template('welcome.html', club=club, competitions=competitions)

MAX_BOOK = 12

@app.route('/purchasePlaces', methods=['POST'])
def purchasePlaces():
    start_time = time.time()
    try:
        # 1. Récupération des données
        competition = next(c for c in competitions if c['name'] == request.form['competition'])
        club = next(c for c in clubs if c['name'] == request.form['club'])
        placesRequired = int(request.form['places'])
        
        # 2. VÉRIFICATION PLACES POSITIVES
        if placesRequired <= 0:
            flash("Erreur : Le nombre de places doit être positif !")
            return render_template('welcome.html', club=club, competitions=competitions)
        
        # 3. VÉRIFICATION DES POINTS
        club_points = int(club['points'])
        if club_points < placesRequired:
            flash(f"Erreur : Votre club n'a que {club_points} points, mais vous demandez {placesRequired} places !")
            return render_template('welcome.html', club=club, competitions=competitions)
        
        # 4. VÉRIFICATION LIMITE DE 12 PLACES
        if placesRequired > MAX_BOOK:
            flash(f"Erreur : Vous ne pouvez pas réserver plus de {MAX_BOOK} places à la fois !")
            return render_template('welcome.html', club=club, competitions=competitions)
        
        # 5. VÉRIFICATION PLACES DISPONIBLES
        available_places = int(competition['numberOfPlaces'])
        if available_places < placesRequired:
            flash(f"Erreur : Il ne reste que {available_places} places disponibles !")
            return render_template('welcome.html', club=club, competitions=competitions)
        
        # 6. ✅ TOUTES LES VÉRIFICATIONS PASSÉES - EFFECTUER LA RÉSERVATION
        
        # Dédution des places de la compétition
        competition['numberOfPlaces'] = available_places - placesRequired
        
        # ⭐ DÉDUCTION DES POINTS DU CLUB (1 point = 1 place)
        club['points'] = club_points - placesRequired
        
        # 💾 SAUVEGARDE DES MODIFICATIONS
        save_success = save_clubs() and save_competitions()
        
        if not save_success:
            flash("Attention : Problème de sauvegarde des données")
        
        # Vérification performance mise à jour < 2 secondes
        update_time = time.time() - start_time
        if update_time > 2:
            app.logger.warning(f"Mise à jour des points trop longue: {update_time:.2f}s")
        
        flash(f'Réservation réussie ! {placesRequired} places réservées pour {competition["name"]}.')
        return render_template('welcome.html', club=club, competitions=competitions)
        
    except StopIteration:
        flash("Erreur : Club ou compétition non trouvé")
        return render_template('welcome.html', club=club, competitions=competitions)
    except ValueError:
        flash("Erreur : Nombre de places invalide")
        return render_template('welcome.html', club=club, competitions=competitions)

@app.route('/points')
def pointsDisplay():
    """Affiche le tableau public des points de tous les clubs - Lecture seule, pas de connexion requise"""
    try:
        start_time = time.time()
        
        # Trier les clubs par points décroissants
        sorted_clubs = sorted(clubs, key=lambda x: int(x['points']), reverse=True)
        
        # Vérification performance < 5 secondes
        load_time = time.time() - start_time
        if load_time > 5:
            app.logger.warning(f"Chargement du tableau des points trop long: {load_time:.2f}s")
        
        return render_template('points.html', clubs=sorted_clubs)
    except Exception as e:
        flash("Erreur lors du chargement du tableau des points")
        return render_template('points.html', clubs=clubs)

@app.route('/logout')
def logout():
    return redirect(url_for('index'))