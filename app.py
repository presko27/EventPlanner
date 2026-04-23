from flask import Flask, render_template, request, redirect, url_for, flash
from pymongo import MongoClient
from bson.objectid import ObjectId
from datetime import datetime

app = Flask(__name__)
app.secret_key = "secret_event_key" # Нужен за flash съобщенията

client = MongoClient('mongodb://localhost:27017/')
db = client['EventPlannerDB']
events_collection = db['events']

# --- ГЛАВНА СТРАНИЦА ---
@app.route('/')
def index():
    events = list(events_collection.find().sort("date", 1))
    return render_template('index.html', events=events)

# --- ДОБАВЯНЕ НА СЪБИТИЕ ---
@app.route('/add', methods=['GET', 'POST'])
def add_event():
    if request.method == 'POST':
        # Взимаме данните от формата
        new_event = {
            "title": request.form.get('title'),
            "eventType": request.form.get('eventType'),
            "organizer": request.form.get('organizer'),
            "date": datetime.strptime(request.form.get('date'), '%Y-%m-%dT%H:%M'),
            "location": {
                "city": request.form.get('city'),
                "address": request.form.get('address')
            },
            "attendees": [], # Първоначално празен масив
            "description": request.form.get('description')
        }
        events_collection.insert_one(new_event)
        flash("Събитието беше добавено успешно!", "success")
        return redirect(url_for('index'))
    return render_template('add_event.html')

# --- СТАТИСТИКИ (АГРЕГАЦИИ) ---
@app.route('/statistics')
def statistics():
    query_type = request.args.get('type', 'none')
    results = []
    title = "Изберете справка"

    if query_type == 'by_city':
        title = "Събития по градове"
        results = list(events_collection.aggregate([
            {"$group": {"_id": "$location.city", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}
        ]))
    elif query_type == 'top_events':
        title = "Топ 3 най-големи събития"
        results = list(events_collection.aggregate([
            {"$project": {"title": 1, "count": {"$size": "$attendees"}}},
            {"$sort": {"count": -1}},
            {"$limit": 3}
        ]))
    elif query_type == 'confirmed_guests':
        title = "Списък на потвърдени участници"
        results = list(events_collection.aggregate([
            {"$unwind": "$attendees"},
            {"$match": {"attendees.status": "confirmed"}},
            {"$project": {"_id": 0, "event": "$title", "name": "$attendees.name", "email": "$attendees.email"}}
        ]))
    elif query_type == 'by_month':
        title = "Събития по месеци"
        results = list(events_collection.aggregate([
            {"$group": {"_id": {"$month": "$date"}, "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}}
        ]))
    elif query_type == 'type_stats':
        title = "Разпределение по тип"
        results = list(events_collection.aggregate([
            {"$group": {"_id": "$eventType", "count": {"$sum": 1}}}
        ]))

    return render_template('statistics.html', results=results, title=title, current_type=query_type)

# --- ФИЛТРИ И ИЗТРИВАНЕ (както преди) ---
@app.route('/filter/<type_val>')
def filter_by_type(type_val):
    events = list(events_collection.find({"eventType": type_val}))
    return render_template('index.html', events=events)

@app.route('/filter_may')
def filter_may():
    # Това е заявка: Read с Date Filter (Твоят бизнес сценарий!)
    start_date = datetime(2026, 5, 1)
    end_date = datetime(2026, 5, 31, 23, 59, 59)
    
    may_events = list(events_collection.find({
        "date": {
            "$gte": start_date,
            "$lte": end_date
        }
    }).sort("date", 1))
    return render_template('index.html', events=may_events)

@app.route('/delete/<event_id>')
def delete_event(event_id):
    events_collection.delete_one({'_id': ObjectId(event_id)})
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)