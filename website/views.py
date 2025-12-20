import os
from flask import Blueprint, render_template, request, flash, redirect, url_for, current_app
from werkzeug.utils import secure_filename
from flask_login import login_required, current_user
from . import db
from .models import Event, Registration
from datetime import datetime, date

views = Blueprint('views', __name__)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@views.route("/create-event", methods=["GET", "POST"])
@login_required
def create_event():
    # only admins can create events
    if current_user.role != "admin":
        flash("Only admins can create events.", category="error")
        return redirect(url_for("views.home"))

    if request.method == "POST":
        title = request.form.get("title")
        description = request.form.get("description")
        location = request.form.get("location")
        date_str = request.form.get("date")
        time_str = request.form.get("time")
        category = request.form.get("category")

        # ---------- image upload ----------
        file = request.files.get("image")
        image_path = None

        if file and file.filename:
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                save_path = os.path.join(
                    current_app.config["UPLOAD_FOLDER"], filename
                )
                file.save(save_path)

                # store path relative to static/
                image_path = f"uploads/{filename}"
            else:
                flash("Image must be PNG, JPG, JPEG or GIF.", category="error")
                return render_template("create_event.html", user=current_user)
        # ----------------------------------

        # simple validation
        if not title or not description or not location or not date_str or not time_str:
            flash("Please fill in all required fields.", category="error")
            return render_template("create_event.html", user=current_user)

        try:
            date = datetime.strptime(date_str, "%Y-%m-%d").date()
            time = datetime.strptime(time_str, "%H:%M").time()
        except ValueError:
            flash("Invalid date or time format.", category="error")
            return render_template("create_event.html", user=current_user)

        new_event = Event(
            title=title,
            description=description,
            location=location,
            date=date,
            time=time,
            category=category,
            image_url=image_path,  # can be None
            creator_id=current_user.id,
        )

        db.session.add(new_event)
        db.session.commit()
        flash("Event created successfully!", category="success")
        return redirect(url_for("views.profile"))

    # GET
    return render_template("create_event.html", user=current_user)

# HOME PAGE – visible for everyone
@views.route('/')
def home():
    today = date.today()

    latest_events = (
        Event.query
        .filter(Event.date >= today)
        .order_by(Event.date, Event.time)
        .limit(3)
        .all()
    )

    return render_template(
        "home.html",
        user=current_user,
        latest_events=latest_events
    )



# ALL EVENTS (user side)
@views.route('/events')
def events_list():
    query = request.args.get('q', '').strip()
    today = date.today()

    base_query = Event.query.filter(Event.date >= today)

    if query:
        events = base_query.filter(Event.title.ilike(f"%{query}%")).order_by(Event.date, Event.time).all()
    else:
        events = base_query.order_by(Event.date, Event.time).all()

    return render_template(
        'events.html',
        events=events,
        user=current_user
    )

# SINGLE EVENT DETAILS
@views.route('/event/<int:event_id>')
def event_detail(event_id):
    event = Event.query.get_or_404(event_id)

    # check if event is in the past
    is_past_event = event.date < date.today()

    # check if current user already booked this event
    already_booked = False
    if current_user.is_authenticated:
        reg = Registration.query.filter_by(
            user_id=current_user.id,
            event_id=event.id
        ).first()
        if reg:
            already_booked = True

    return render_template(
        'event_detail.html',
        event=event,
        already_booked=already_booked,
        is_past_event=is_past_event,
        user=current_user
    )


# BOOK EVENT (only users, not admins)
@views.route('/event/<int:event_id>/book', methods=['POST'])
@login_required
def book_event(event_id):
    event = Event.query.get_or_404(event_id)

    # only normal users can book
    if current_user.role != 'user':
        flash("Only users can book events.", "error")
        return redirect(url_for('views.event_detail', event_id=event.id))

    # check if already booked
    existing = Registration.query.filter_by(
        user_id=current_user.id,
        event_id=event.id
    ).first()

    if existing:
        flash("You already booked this event.", "error")
        return redirect(url_for('views.event_detail', event_id=event.id))

    # create booking
    booking = Registration(user_id=current_user.id, event_id=event.id)
    db.session.add(booking)
    db.session.commit()

    flash("Event booked successfully!", "success")
    return redirect(url_for('views.profile'))

@views.route("/event/<int:event_id>/edit", methods=["GET", "POST"])
@login_required
def edit_event(event_id):
    event = Event.query.get_or_404(event_id)

    # only the admin who created this event can edit it
    if current_user.role != "admin" or event.creator_id != current_user.id:
        flash("You are not allowed to edit this event.", category="error")
        return redirect(url_for("views.profile"))

    if request.method == "POST":
        title = request.form.get("title")
        description = request.form.get("description")
        location = request.form.get("location")
        date_str = request.form.get("date")
        time_str = request.form.get("time")
        category = request.form.get("category")

        # ---------- image upload (optional change) ----------
        file = request.files.get("image")
        if file and file.filename:
            if allowed_file(file.filename):
                filename = secure_filename(file.filename)
                save_path = os.path.join(
                    current_app.config["UPLOAD_FOLDER"], filename
                )
                file.save(save_path)

                # replace old image path
                event.image_url = f"uploads/{filename}"
            else:
                flash("Image must be PNG, JPG, JPEG or GIF.", category="error")
                return render_template(
                    "edit_event.html", user=current_user, event=event
                )
        # ----------------------------------------------------

        if not title or not description or not location or not date_str or not time_str:
            flash("Please fill in all required fields.", category="error")
            return render_template(
                "edit_event.html", user=current_user, event=event
            )

        try:
            event.date = datetime.strptime(date_str, "%Y-%m-%d").date()
            event.time = datetime.strptime(time_str, "%H:%M").time()
        except ValueError:
            flash("Invalid date or time format.", category="error")
            return render_template(
                "edit_event.html", user=current_user, event=event
            )

        # update text fields
        event.title = title
        event.description = description
        event.location = location
        event.category = category

        db.session.commit()
        flash("Event updated successfully!", category="success")
        return redirect(url_for("views.profile"))

    # GET – pre-fill form
    return render_template("edit_event.html", user=current_user, event=event)


# DELETE EVENT (admin, only own events)
@views.route('/event/<int:event_id>/delete', methods=['POST'])
@login_required
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)

    if current_user.role != 'admin' or event.creator_id != current_user.id:
        flash("You can delete only your own events.", "error")
        return redirect(url_for('views.event_detail', event_id=event.id))

    # remove registrations for this event too
    Registration.query.filter_by(event_id=event.id).delete()

    db.session.delete(event)
    db.session.commit()
    flash("Event deleted.", "success")
    return redirect(url_for('views.profile'))


# PROFILE PAGE – only for logged-in users
@views.route("/profile")
@login_required
def profile():
    if current_user.role == "admin":
        admin_events = (
            Event.query
            .filter_by(creator_id=current_user.id)
            .order_by(Event.date, Event.time)
            .all()
        )
        return render_template(
            "profile.html",
            user=current_user,
            events=admin_events,
            bookings=None,     # later for users
        )
    else:
        # Normal user – show events they have booked
        booked_events = (
            Event.query
            .join(Registration, Registration.event_id == Event.id)
            .filter(Registration.user_id == current_user.id)
            .order_by(Event.date, Event.time)
            .all()
        )
        return render_template(
            "profile.html",
            user=current_user,
            events=None,  # admin-only
            booked_events=booked_events,
        )
# CANCEL BOOKING (only for logged-in users)
@views.route('/event/<int:event_id>/cancel', methods=['POST'])
@login_required
def cancel_booking(event_id):
    event = Event.query.get_or_404(event_id)

    # find this user's registration for this event
    reg = Registration.query.filter_by(
        user_id=current_user.id,
        event_id=event.id
    ).first()

    if not reg:
        flash("You don't have a booking for this event.", "error")
        return redirect(url_for('views.event_detail', event_id=event.id))

    db.session.delete(reg)
    db.session.commit()

    flash("Your booking was cancelled.", "success")
    return redirect(url_for('views.profile'))
