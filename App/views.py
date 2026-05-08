# views.py

import json
import uuid

from decimal import Decimal
from datetime import date

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Sum, Q
from django.db import transaction
from django.utils import timezone

from .models import *


# =========================================================
# COMMON RESPONSES
# =========================================================

def json_success(message, data=None, status=200):

    return JsonResponse({
        'status': True,
        'message': message,
        'data': data
    }, status=status)


def json_error(message, status=400):

    return JsonResponse({
        'status': False,
        'message': message
    }, status=status)


# =========================================================
# DASHBOARD
# =========================================================

def dashboard(request):

    data = {

        'total_rooms': Room.objects.count(),

        'available_rooms': Room.objects.filter(
            status='AVAILABLE'
        ).count(),

        'occupied_rooms': Room.objects.filter(
            status='OCCUPIED'
        ).count(),

        'reserved_rooms': Room.objects.filter(
            status='RESERVED'
        ).count(),

        'maintenance_rooms': Room.objects.filter(
            status='MAINTENANCE'
        ).count(),
    }

    return json_success(
        'Dashboard data fetched',
        data
    )


# =========================================================
# ROOM CATEGORY LIST
# =========================================================

def room_categories(request):

    categories = RoomCategory.objects.all()

    data = []

    for category in categories:

        data.append({

            'id': category.id,
            'name': category.name,
            'category_type': category.category_type,
            'capacity': category.capacity,
            'price_per_day': str(
                category.price_per_day
            ),
            'description': category.description
        })

    return json_success(
        'Categories fetched',
        data
    )


# =========================================================
# ADD ROOM CATEGORY
# =========================================================

@csrf_exempt
def add_room_category(request):

    if request.method != 'POST':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        data = json.loads(request.body)

        name = data.get('name')

        if not name:

            return json_error(
                'Category name required'
            )

        category = RoomCategory.objects.create(

            name=name,

            category_type=data.get(
                'category_type'
            ),

            capacity=data.get(
                'capacity'
            ),

            price_per_day=data.get(
                'price_per_day'
            ),

            description=data.get(
                'description'
            )
        )

        return json_success(
            'Room category added',
            {
                'id': category.id
            },
            201
        )

    except Exception as e:

        return json_error(str(e), 500)


# =========================================================
# EDIT ROOM CATEGORY
# =========================================================

@csrf_exempt
def edit_room_category(request, id):

    if request.method != 'PUT':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        category = RoomCategory.objects.get(
            id=id
        )

        data = json.loads(request.body)

        category.name = data.get('name')

        category.category_type = data.get(
            'category_type'
        )

        category.capacity = data.get(
            'capacity'
        )

        category.price_per_day = data.get(
            'price_per_day'
        )

        category.description = data.get(
            'description'
        )

        category.save()

        return json_success(
            'Room category updated'
        )

    except RoomCategory.DoesNotExist:

        return json_error(
            'Category not found',
            404
        )

    except Exception as e:

        return json_error(str(e), 500)


# =========================================================
# DELETE ROOM CATEGORY
# =========================================================

@csrf_exempt
def delete_room_category(request, id):

    if request.method != 'DELETE':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        category = RoomCategory.objects.get(
            id=id
        )

        category.delete()

        return json_success(
            'Room category deleted'
        )

    except RoomCategory.DoesNotExist:

        return json_error(
            'Category not found',
            404
        )


# =========================================================
# ROOM LIST
# =========================================================

def rooms(request):

    rooms = Room.objects.select_related(
        'category'
    )

    data = []

    for room in rooms:

        data.append({

            'id': room.id,
            'room_number': room.room_number,
            'category': {
                'id': room.category_id,
                'name': room.category.name,
                'category_type': room.category.category_type,
                'price_per_day': str(
                    room.category.price_per_day
                ),
            },
            'floor': room.floor,
            # 'base_price': str(
            #     room.base_price
            # ),
            'status': room.status
        })

    return json_success(
        'Rooms fetched',
        data
    )


# =========================================================
# ADD ROOM
# =========================================================

@csrf_exempt
def add_room(request):

    if request.method != 'POST':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        data = json.loads(request.body)

        existing_room = Room.objects.filter(
            room_number=data.get(
                'room_number'
            )
        ).exists()

        if existing_room:

            return json_error(
                'Room already exists'
            )

        room = Room.objects.create(

            room_number=data.get(
                'room_number'
            ),

            category_id=data.get(
                'category'
            ),

            floor=data.get('floor'),

            # base_price=data.get(
            #     'base_price'
            # ),

            status=data.get('status')
        )

        return json_success(
            'Room added',    
            {
                'id': room.id
            },
            201
        )

    except Exception as e:

        return json_error(str(e), 500)


# =========================================================
# EDIT ROOM
# =========================================================

@csrf_exempt
def edit_room(request, id):

    if request.method != 'PUT':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        room = Room.objects.get(id=id)

        data = json.loads(request.body)

        room.room_number = data.get(
            'room_number'
        )

        room.category_id = data.get(
            'category'
        )

        room.floor = data.get('floor')

        room.base_price = data.get(
            'base_price'
        )

        room.status = data.get('status')

        room.save()

        return json_success(
            'Room updated'
        )

    except Room.DoesNotExist:

        return json_error(
            'Room not found',
            404
        )

    except Exception as e:

        return json_error(str(e), 500)


# =========================================================
# DELETE ROOM
# =========================================================

@csrf_exempt
def delete_room(request, id):

    if request.method != 'DELETE':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        room = Room.objects.get(id=id)

        room.delete()

        return json_success(
            'Room deleted'
        )

    except Room.DoesNotExist:

        return json_error(
            'Room not found',
            404
        )


# =========================================================
# INSTANT BOOKING
# =========================================================

@csrf_exempt
@transaction.atomic
def instant_booking(request):

    if request.method != 'POST':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        data = json.loads(request.body)

        room = Room.objects.get(
            id=data.get('room')
        )

        if room.status != 'AVAILABLE':

            return json_error(
                'Room not available'
            )

        phone = data.get('phone')

        if len(phone) < 10:

            return json_error(
                'Invalid phone number'
            )

        advance_payment = Decimal(
            data.get('advance_payment', 0)
        )

        if advance_payment < 0:

            return json_error(
                'Invalid payment amount'
            )

        guest = Guest.objects.create(

            full_name=data.get(
                'guest_name'
            ),

            phone_number=phone,

            address=data.get(
                'address'
            ),

            id_proof=data.get('id_proof') or ''
        )

        booking = Booking.objects.create(

            booking_id=str(uuid.uuid4())[:8],

            guest=guest,

            room=room,

            check_in=timezone.now(),

            expected_check_out=data.get(
                'expected_check_out'
            ),

            number_of_guests=data.get(
                'number_of_guests'
            ),

            tariff_amount=data.get(
                'tariff_amount'
            ),

            advance_payment=advance_payment,

            total_paid=advance_payment,

            status='CHECKED_IN',
            assisted_by=data.get('assisted_by')
        )

        room.status = 'OCCUPIED'

        room.save()

        if advance_payment > 0:

            Payment.objects.create(
                booking=booking,
                amount=advance_payment,
                payment_method='CASH'
            )

        return json_success(
            'Booking successful',
            {
                'booking_id': booking.id
            },
            201
        )

    except Room.DoesNotExist:

        return json_error(
            'Room not found',
            404
        )

    except Exception as e:

        return json_error(str(e), 500)


# =========================================================
# PRE BOOKING
# =========================================================

@csrf_exempt
@transaction.atomic
def pre_booking(request):

    if request.method != 'POST':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        data = json.loads(request.body)

        room = Room.objects.get(
            id=data.get('room')
        )

        new_checkin = data.get(
            'check_in'
        )

        new_checkout = data.get(
            'check_out'
        )

        overlap = Booking.objects.filter(

            room=room,

            status__in=[
                'PRE_BOOKED',
                'CHECKED_IN'
            ]

        ).filter(

            Q(check_in__lt=new_checkout)
            &
            Q(expected_check_out__gt=new_checkin)

        ).exists()

        if overlap:

            return json_error(
                'Room already booked for selected dates'
            )

        guest = Guest.objects.create(

            full_name=data.get(
                'guest_name'
            ),

            phone_number=data.get(
                'phone'
            ),

            address=data.get(
                'address'
            ),

            id_proof=data.get('id_proof') or ''
        )

        booking = Booking.objects.create(

            booking_id=str(uuid.uuid4())[:8],

            guest=guest,

            room=room,

            check_in=new_checkin,

            expected_check_out=new_checkout,

            number_of_guests=data.get(
                'number_of_guests'
            ),

            tariff_amount=data.get(
                'tariff_amount'
            ),

            advance_payment=data.get(
                'advance_payment'
            ),

            total_paid=data.get(
                'advance_payment'
            ),

            status='PRE_BOOKED',
            assisted_by=data.get('assisted_by')
        )

        room.status = 'RESERVED'

        room.save()

        return json_success(
            'Pre booking successful',
            {
                'booking_id': booking.id
            },
            201
        )

    except Exception as e:

        return json_error(str(e), 500)


# =========================================================
# BOOKINGS LIST (for frontend list/table)
# =========================================================

def _booking_status_front(status):
    s = (status or '').upper()
    if s == 'PRE_BOOKED':
        return 'confirmed'
    if s == 'CHECKED_IN':
        return 'checked_in'
    if s == 'CHECKED_OUT':
        return 'checked_out'
    return (status or 'pending').lower()


def _booking_to_dict(b):
    room = b.room
    category = getattr(room, 'category', None)
    net_amount = b.tariff_amount
    amount_paid = b.total_paid
    amount_due = (net_amount or 0) - (amount_paid or 0)
    if amount_due < 0:
        amount_due = 0

    return {
        'id': b.id,
        'status': _booking_status_front(b.status),
        'check_in_date': b.check_in.date().isoformat() if b.check_in else None,
        'check_out_date': b.expected_check_out.date().isoformat() if b.expected_check_out else None,
        'check_in_at': b.check_in.isoformat() if b.check_in else None,
        'check_out_at': b.actual_check_out.isoformat() if b.actual_check_out else None,
        'total_amount': str(net_amount or 0),
        'net_amount': str(net_amount or 0),
        'amount_paid': str(amount_paid or 0),
        'amount_due': str(amount_due or 0),
        'guest': {
            'full_name': getattr(b.guest, 'full_name', ''),
            'phone': getattr(b.guest, 'phone_number', ''),
        },
        'room': {
            'id': room.id,
            'room_number': room.room_number,
            'room_type': {'id': category.id, 'name': category.name} if category else None,
        },
    }


def bookings(request):
    if request.method != 'GET':
        return json_error('Invalid request method', 405)

    qs = Booking.objects.select_related('guest', 'room', 'room__category').order_by('-created_at')

    status_filter = request.GET.get('status')
    search = request.GET.get('search')

    if status_filter:
        sf = status_filter.lower()
        if sf in ['confirmed', 'reserved', 'pre_booked']:
            qs = qs.filter(status='PRE_BOOKED')
        elif sf in ['checked_in', 'in_house']:
            qs = qs.filter(status='CHECKED_IN')
        elif sf in ['checked_out', 'past']:
            qs = qs.filter(status='CHECKED_OUT')

    if search:
        s = search.strip()
        qs = qs.filter(
            Q(guest__full_name__icontains=s)
            | Q(guest__phone_number__icontains=s)
            | Q(room__room_number__icontains=s)
            | Q(room__category__name__icontains=s)
        )

    items = list(qs[:500])
    return json_success('Bookings fetched', [_booking_to_dict(b) for b in items])


# =========================================================
# CHECK IN
# =========================================================

@csrf_exempt
def check_in_guest(request, id):

    if request.method != 'POST':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        booking = Booking.objects.get(id=id)

        # Prevent repeated checkin
        if booking.status == 'CHECKED_IN':

            return json_error(
                'Guest already checked in'
            )

        # Prevent checkin after checkout
        if booking.status == 'CHECKED_OUT':

            return json_error(
                'Guest already checked out'
            )

        booking.status = 'CHECKED_IN'

        booking.save()

        room = booking.room

        room.status = 'OCCUPIED'

        room.save()

        return json_success(

            'Guest checked in',

            {
                'booking_id': booking.id,
                'booking_status': booking.status,
                'room_number': room.room_number,
                'room_status': room.status,
                'guest_name': booking.guest.full_name
            }
        )

    except Booking.DoesNotExist:

        return json_error(
            'Booking not found',
            404
        )


# =========================================================
# CHECK OUT
# =========================================================

@csrf_exempt
def check_out_guest(request, id):

    if request.method != 'POST':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        booking = Booking.objects.get(id=id)

        # ============================================
        # PREVENT REPEATED CHECKOUT
        # ============================================

        if booking.status == 'CHECKED_OUT':

            return json_error(
                'Guest already checked out'
            )

        # ============================================
        # PREVENT INVALID CHECKOUT
        # ============================================

        if booking.status == 'PRE_BOOKED':

            return json_error(
                'Guest not checked in yet'
            )

        # ============================================
        # CALCULATE PENDING AMOUNT
        # ============================================

        pending_amount = (

            booking.tariff_amount

            -

            booking.total_paid
        )

        # ============================================
        # UPDATE BOOKING
        # ============================================

        booking.status = 'CHECKED_OUT'

        booking.actual_check_out = timezone.now()

        booking.save()

        # ============================================
        # UPDATE ROOM
        # ============================================

        room = booking.room

        room.status = 'AVAILABLE'

        room.save()

        # ============================================
        # RESPONSE
        # ============================================

        return json_success(

            'Guest checked out',

            {
                'booking_id': booking.id,

                'booking_status': booking.status,

                'room_number': room.room_number,

                'room_status': room.status,

                'guest_name': booking.guest.full_name,

                'checked_out_at': booking.actual_check_out,

                'tariff_amount': str(
                    booking.tariff_amount
                ),

                'total_paid': str(
                    booking.total_paid
                ),

                'pending_amount': str(
                    pending_amount
                )
            }
        )

    except Booking.DoesNotExist:

        return json_error(
            'Booking not found',
            404
        )

# =========================================================
# PAYMENT
# =========================================================

@csrf_exempt
def payment_view(request):

    if request.method == 'GET':

        payments = Payment.objects.select_related('booking', 'booking__guest').order_by('-created_at')

        data = []

        for payment in payments:

            data.append({

                'id': payment.id,
                'booking': {
                    'id': payment.booking.id,
                    'booking_id': payment.booking.booking_id,
                    'guest_name': payment.booking.guest.full_name
                },
                'amount': str(payment.amount),
                'payment_method': payment.payment_method,
                'note': payment.note,
                'created_at': payment.created_at
            })

        return json_success(
            'Payments fetched',
            data
        )

    if request.method != 'POST':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        data = json.loads(request.body)

        booking = Booking.objects.get(
            id=data.get('booking')
        )

        amount = Decimal(
            data.get('amount')
        )

        if amount <= 0:

            return json_error(
                'Invalid amount'
            )

        Payment.objects.create(

            booking=booking,

            amount=amount,

            payment_method=data.get(
                'payment_method'
            ),

            note=data.get('note')
        )

        total_paid = Payment.objects.filter(
            booking=booking
        ).aggregate(
            Sum('amount')
        )['amount__sum'] or 0

        booking.total_paid = total_paid

        booking.save()

        return json_success(
            'Payment added'
        )

    except Booking.DoesNotExist:

        return json_error(
            'Booking not found',
            404
        )

    except Exception as e:

        return json_error(str(e), 500)


# =========================================================
# WITHDRAWAL
# =========================================================

@csrf_exempt
def withdrawal_view(request):

    if request.method == 'GET':

        withdrawals = Withdrawal.objects.all()

        data = []

        for withdrawal in withdrawals:

            data.append({

                'id': withdrawal.id,
                'amount': str(
                    withdrawal.amount
                ),
                'purpose': withdrawal.purpose,
                'authorized_by': withdrawal.authorized_by,
                'created_at': withdrawal.created_at
            })

        return json_success(
            'Withdrawals fetched',
            data
        )

    if request.method == 'POST':

        try:

            data = json.loads(request.body)

            withdrawal = Withdrawal.objects.create(

                amount=data.get('amount'),

                purpose=data.get('purpose'),

                authorized_by='Admin'
            )

            return json_success(
                'Withdrawal added',
                {
                    'id': withdrawal.id
                },
                201
            )

        except Exception as e:

            return json_error(str(e), 500)


# =========================================================
# DAILY INCOME
# =========================================================
from django.utils import timezone
from django.db.models import Sum


def daily_income(request):

    today = timezone.localdate()

    payments = Payment.objects.filter(
        created_at__date=today
    )

    withdrawals = Withdrawal.objects.filter(
        created_at__date=today
    )

    total_income = payments.aggregate(
        Sum('amount')
    )['amount__sum'] or 0

    total_withdrawals = withdrawals.aggregate(
        Sum('amount')
    )['amount__sum'] or 0

    net_income = (
        total_income
        -
        total_withdrawals
    )

    data = {

        'total_income': total_income,

        'total_withdrawals': total_withdrawals,

        'net_income': net_income
    }

    return json_success(
        'Daily income fetched',
        data
    )

# =========================================================
# BOOKINGS BY DATE
# =========================================================

from datetime import datetime

from django.views.decorators.csrf import csrf_exempt


@csrf_exempt
def bookings_by_date(request):

    if request.method != 'GET':

        return json_error(
            'Invalid request method',
            405
        )

    try:

        selected_date = request.GET.get(
            'date'
        )

        if not selected_date:

            return json_error(
                'Date is required'
            )

        # ============================================
        # CONVERT TO DATE
        # ============================================

        selected_date = datetime.strptime(
            selected_date,
            '%Y-%m-%d'
        ).date()

        # ============================================
        # FETCH BOOKINGS
        # ============================================

        bookings = Booking.objects.select_related(
            'guest',
            'room',
            'room__category'
        ).filter(
            check_in__date=selected_date
        )

        # ============================================
        # RESPONSE
        # ============================================

        data = []

        for booking in bookings:

            data.append({

                'booking_id': booking.id,

                'guest_name': booking.guest.full_name,

                'room_number': booking.room.room_number,

                'room_category': booking.room.category.name,

                'ac_type': booking.room.category.category_type,

                'status': booking.status,

                'check_in': booking.check_in,

                'expected_check_out': booking.expected_check_out,

                'tariff_amount': str(
                    booking.tariff_amount
                ),

                'total_paid': str(
                    booking.total_paid
                ),

                'assisted_by': booking.assisted_by
            })

        return json_success(

            'Bookings fetched',

            {
                'date': selected_date,
                'total_bookings': len(data),
                'bookings': data
            }
        )

    except Exception as e:

        return json_error(
            str(e),
            500
        )