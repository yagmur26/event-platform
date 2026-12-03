from flask import Blueprint, render_template, request
from app.models.event import Event
from app.models.category import Category

events_bp = Blueprint('events', __name__, url_prefix='/events')

@events_bp.route('/')
def list_events():
    events = Event.query.all()
    categories = Category.query.all()
    return render_template('events.html', events=events, categories=categories)

@events_bp.route('/<int:event_id>')
def detail(event_id):
    event = Event.query.get_or_404(event_id)
    return render_template('event_detail.html', event=event)