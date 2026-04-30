import json
from datetime import date
from decimal import Decimal, InvalidOperation

from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.db.models import Q, Sum
from django.core.exceptions import ValidationError

from .models import RoomType, Room, Guest, Booking, Payment, Expense


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def ok(data=None, status=200):
    return JsonResponse({'success': True, 'data': data}, status=status)

def err(message, status=400):
    return JsonResponse({'success': False, 'error': message}, status=status)

def parse_body(request):
    try:
        return json.loads(request.body)
    except Exception:
        return {}

def paginate(qs, request):
    try:
        page = max(1, int(request.GET.get('page', 1)))
        per_page = min(100, int(request.GET.get('per_page', 20)))
    except ValueError:
        page, per_page = 1, 20
    total = qs.count()
    start = (page - 1) * per_page
    items = qs[start:start + per_page]
    return items, {'total': total, 'page': page, 'per_page': per_page, 'pages': -(-total // per_page)}


# ─────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────

@csrf_exempt
def dashboard(request):
    if request.method != 'GET':
        return err('Method not allowed', 405)

    today = date.today()
    month_start = today.replace(day=1)

    monthly_revenue = Payment.objects.filter(
        status='completed', paid_at__date__gte=month_start
    ).aggregate(t=Sum('amount'))['t'] or Decimal('0')

    monthly_expenses = Expense.objects.filter(
        date__gte=month_start
    ).aggregate(t=Sum('amount'))['t'] or Decimal('0')

    pending_due = sum(
        b.amount_due
        for b in Booking.objects.filter(
            payment_status__in=['unpaid', 'partial'],
            status__in=['confirmed', 'checked_in', 'checked_out']
        ).prefetch_related('payments')
    )

    return ok({
        'rooms': {
            'total': Room.objects.count(),
            'available': Room.objects.filter(status='available').count(),
            'occupied': Room.objects.filter(status='occupied').count(),
            'reserved': Room.objects.filter(status='reserved').count(),
            'maintenance': Room.objects.filter(status='maintenance').count(),
        },
        'bookings': {
            'active': Booking.objects.filter(status__in=['confirmed', 'checked_in']).count(),
            'todays_checkins': Booking.objects.filter(check_in_date=today, status__in=['confirmed', 'pending']).count(),
            'todays_checkouts': Booking.objects.filter(check_out_date=today, status='checked_in').count(),
            'pending': Booking.objects.filter(status='pending').count(),
        },
        'guests': {
            'total': Guest.objects.count(),
        },
        'finance': {
            'monthly_revenue': str(monthly_revenue),
            'monthly_expenses': str(monthly_expenses),
            'monthly_profit': str(monthly_revenue - monthly_expenses),
            'pending_payments': str(pending_due),
        },
    })


# ─────────────────────────────────────────────
# Room Types
# ─────────────────────────────────────────────

@method_decorator(csrf_exempt, name='dispatch')
class RoomTypeListView(View):

    def get(self, request):
        room_types = RoomType.objects.all()
        return ok([rt.to_dict() for rt in room_types])

    def post(self, request):
        data = parse_body(request)
        name = data.get('name', '').strip()
        if not name:
            return err('Name is required.')
        try:
            base_price = Decimal(str(data.get('base_price', 0)))
            if base_price < 0:
                raise ValueError
        except (InvalidOperation, ValueError):
            return err('Invalid base_price.')
        rt = RoomType.objects.create(
            name=name,
            description=data.get('description', ''),
            base_price=base_price,
        )
        return ok(rt.to_dict(), status=201)


@method_decorator(csrf_exempt, name='dispatch')
class RoomTypeDetailView(View):

    def _get(self, pk):
        try:
            return RoomType.objects.get(pk=pk)
        except RoomType.DoesNotExist:
            return None

    def get(self, request, pk):
        rt = self._get(pk)
        if not rt:
            return err('Room type not found.', 404)
        return ok(rt.to_dict())

    def put(self, request, pk):
        rt = self._get(pk)
        if not rt:
            return err('Room type not found.', 404)
        data = parse_body(request)
        if 'name' in data:
            rt.name = data['name'].strip()
        if 'description' in data:
            rt.description = data['description']
        if 'base_price' in data:
            try:
                rt.base_price = Decimal(str(data['base_price']))
            except InvalidOperation:
                return err('Invalid base_price.')
        rt.save()
        return ok(rt.to_dict())

    def delete(self, request, pk):
        rt = self._get(pk)
        if not rt:
            return err('Room type not found.', 404)
        if rt.rooms.exists():
            return err('Cannot delete: rooms are using this type.')
        rt.delete()
        return ok({'deleted': pk})


# ─────────────────────────────────────────────
# Rooms
# ─────────────────────────────────────────────

@method_decorator(csrf_exempt, name='dispatch')
class RoomListView(View):

    def get(self, request):
        qs = Room.objects.select_related('room_type').all()

        status_filter = request.GET.get('status')
        room_type = request.GET.get('room_type')
        floor = request.GET.get('floor')
        check_in = request.GET.get('check_in')
        check_out = request.GET.get('check_out')

        if status_filter:
            qs = qs.filter(status=status_filter)
        if room_type:
            qs = qs.filter(room_type_id=room_type)
        if floor:
            qs = qs.filter(floor=floor)

        # Exclude rooms already booked for given date range
        if check_in and check_out:
            booked_ids = Booking.objects.filter(
                status__in=['confirmed', 'checked_in', 'pending'],
                check_in_date__lt=check_out,
                check_out_date__gt=check_in,
            ).values_list('room_id', flat=True)
            qs = qs.exclude(id__in=booked_ids)

        items, meta = paginate(qs, request)
        return ok({'rooms': [r.to_dict() for r in items], 'meta': meta})

    def post(self, request):
        data = parse_body(request)
        required = ['room_number', 'room_type', 'price_per_night']
        for field in required:
            if not data.get(field):
                return err(f'{field} is required.')
        try:
            room_type = RoomType.objects.get(pk=data['room_type'])
        except RoomType.DoesNotExist:
            return err('Room type not found.')
        try:
            price = Decimal(str(data['price_per_night']))
            if price < 0:
                raise ValueError
        except (InvalidOperation, ValueError):
            return err('Invalid price_per_night.')
        if Room.objects.filter(room_number=data['room_number']).exists():
            return err('Room number already exists.')
        room = Room.objects.create(
            room_number=data['room_number'].strip(),
            room_type=room_type,
            floor=int(data.get('floor', 1)),
            price_per_night=price,
            capacity=int(data.get('capacity', 1)),
            description=data.get('description', ''),
            amenities=data.get('amenities', ''),
        )
        return ok(room.to_dict(), status=201)


@method_decorator(csrf_exempt, name='dispatch')
class RoomDetailView(View):

    def _get(self, pk):
        try:
            return Room.objects.select_related('room_type').get(pk=pk)
        except Room.DoesNotExist:
            return None

    def get(self, request, pk):
        room = self._get(pk)
        if not room:
            return err('Room not found.', 404)
        return ok(room.to_dict())

    def put(self, request, pk):
        room = self._get(pk)
        if not room:
            return err('Room not found.', 404)
        data = parse_body(request)
        if 'room_type' in data:
            try:
                room.room_type = RoomType.objects.get(pk=data['room_type'])
            except RoomType.DoesNotExist:
                return err('Room type not found.')
        if 'price_per_night' in data:
            try:
                room.price_per_night = Decimal(str(data['price_per_night']))
            except InvalidOperation:
                return err('Invalid price_per_night.')
        for field in ['floor', 'capacity']:
            if field in data:
                setattr(room, field, int(data[field]))
        for field in ['description', 'amenities']:
            if field in data:
                setattr(room, field, data[field])
        if 'status' in data:
            if data['status'] not in dict(Room.STATUS_CHOICES):
                return err('Invalid status.')
            room.status = data['status']
        room.save()
        return ok(room.to_dict())

    def delete(self, request, pk):
        room = self._get(pk)
        if not room:
            return err('Room not found.', 404)
        if room.bookings.filter(status__in=['confirmed', 'checked_in']).exists():
            return err('Cannot delete: room has active bookings.')
        room.delete()
        return ok({'deleted': pk})


# ─────────────────────────────────────────────
# Guests
# ─────────────────────────────────────────────

@method_decorator(csrf_exempt, name='dispatch')
class GuestListView(View):

    def get(self, request):
        qs = Guest.objects.all()
        search = request.GET.get('search')
        if search:
            qs = qs.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search) |
                Q(phone__icontains=search)
            )
        qs = qs.order_by('-created_at')
        items, meta = paginate(qs, request)
        return ok({'guests': [g.to_dict() for g in items], 'meta': meta})

    def post(self, request):
        data = parse_body(request)
        required = ['first_name', 'last_name', 'email', 'phone']
        for field in required:
            if not data.get(field, '').strip():
                return err(f'{field} is required.')
        if Guest.objects.filter(email=data['email']).exists():
            return err('A guest with this email already exists.')
        guest = Guest.objects.create(
            first_name=data['first_name'].strip(),
            last_name=data['last_name'].strip(),
            email=data['email'].strip().lower(),
            phone=data['phone'].strip(),
            address=data.get('address', ''),
            city=data.get('city', ''),
            state=data.get('state', ''),
            id_type=data.get('id_type', ''),
            id_number=data.get('id_number', ''),
            date_of_birth=data.get('date_of_birth') or None,
        )
        return ok(guest.to_dict(), status=201)


@method_decorator(csrf_exempt, name='dispatch')
class GuestDetailView(View):

    def _get(self, pk):
        try:
            return Guest.objects.get(pk=pk)
        except Guest.DoesNotExist:
            return None

    def get(self, request, pk):
        guest = self._get(pk)
        if not guest:
            return err('Guest not found.', 404)
        data = guest.to_dict()
        data['bookings'] = [b.to_dict() for b in guest.bookings.select_related('room').all()]
        return ok(data)

    def put(self, request, pk):
        guest = self._get(pk)
        if not guest:
            return err('Guest not found.', 404)
        data = parse_body(request)
        str_fields = ['first_name', 'last_name', 'phone', 'address', 'city', 'state', 'id_type', 'id_number']
        for field in str_fields:
            if field in data:
                setattr(guest, field, data[field].strip())
        if 'email' in data:
            email = data['email'].strip().lower()
            if Guest.objects.filter(email=email).exclude(pk=pk).exists():
                return err('Email already used by another guest.')
            guest.email = email
        if 'date_of_birth' in data:
            guest.date_of_birth = data['date_of_birth'] or None
        guest.save()
        return ok(guest.to_dict())

    def delete(self, request, pk):
        guest = self._get(pk)
        if not guest:
            return err('Guest not found.', 404)
        if guest.bookings.filter(status__in=['confirmed', 'checked_in']).exists():
            return err('Cannot delete: guest has active bookings.')
        guest.delete()
        return ok({'deleted': pk})


# ─────────────────────────────────────────────
# Bookings
# ─────────────────────────────────────────────

def _check_room_availability(room, check_in, check_out, exclude_booking_id=None):
    qs = Booking.objects.filter(
        room=room,
        status__in=['confirmed', 'checked_in', 'pending'],
        check_in_date__lt=check_out,
        check_out_date__gt=check_in,
    )
    if exclude_booking_id:
        qs = qs.exclude(pk=exclude_booking_id)
    return not qs.exists()


@method_decorator(csrf_exempt, name='dispatch')
class BookingListView(View):

    def get(self, request):
        qs = Booking.objects.select_related('guest', 'room', 'room__room_type').prefetch_related('payments')

        status_filter = request.GET.get('status')
        payment_status = request.GET.get('payment_status')
        guest_id = request.GET.get('guest')
        room_id = request.GET.get('room')
        date_filter = request.GET.get('date')        # bookings active on this date
        search = request.GET.get('search')
        today_checkins = request.GET.get('today_checkins')
        today_checkouts = request.GET.get('today_checkouts')

        if status_filter:
            qs = qs.filter(status=status_filter)
        if payment_status:
            qs = qs.filter(payment_status=payment_status)
        if guest_id:
            qs = qs.filter(guest_id=guest_id)
        if room_id:
            qs = qs.filter(room_id=room_id)
        if date_filter:
            qs = qs.filter(check_in_date__lte=date_filter, check_out_date__gte=date_filter)
        if search:
            qs = qs.filter(
                Q(guest__first_name__icontains=search) |
                Q(guest__last_name__icontains=search) |
                Q(room__room_number__icontains=search)
            )
        if today_checkins:
            qs = qs.filter(check_in_date=date.today(), status__in=['confirmed', 'pending'])
        if today_checkouts:
            qs = qs.filter(check_out_date=date.today(), status='checked_in')

        items, meta = paginate(qs, request)
        return ok({'bookings': [b.to_dict() for b in items], 'meta': meta})

    def post(self, request):
        data = parse_body(request)
        required = ['guest', 'room', 'check_in_date', 'check_out_date']
        for field in required:
            if not data.get(field):
                return err(f'{field} is required.')
        try:
            guest = Guest.objects.get(pk=data['guest'])
        except Guest.DoesNotExist:
            return err('Guest not found.')
        try:
            room = Room.objects.get(pk=data['room'])
        except Room.DoesNotExist:
            return err('Room not found.')

        check_in = data['check_in_date']
        check_out = data['check_out_date']

        if check_out <= check_in:
            return err('Check-out must be after check-in.')
        if not _check_room_availability(room, check_in, check_out):
            return err('Room is not available for the selected dates.')

        try:
            discount = Decimal(str(data.get('discount', 0)))
        except InvalidOperation:
            return err('Invalid discount.')

        num_nights = (date.fromisoformat(check_out) - date.fromisoformat(check_in)).days
        total = room.price_per_night * num_nights

        booking = Booking.objects.create(
            guest=guest,
            room=room,
            check_in_date=check_in,
            check_out_date=check_out,
            num_guests=int(data.get('num_guests', 1)),
            discount=discount,
            total_amount=total,
            notes=data.get('notes', ''),
            status='pending',
        )
        return ok(booking.to_dict(include_payments=True), status=201)


@method_decorator(csrf_exempt, name='dispatch')
class BookingDetailView(View):

    def _get(self, pk):
        try:
            return Booking.objects.select_related('guest', 'room', 'room__room_type').prefetch_related('payments').get(pk=pk)
        except Booking.DoesNotExist:
            return None

    def get(self, request, pk):
        booking = self._get(pk)
        if not booking:
            return err('Booking not found.', 404)
        return ok(booking.to_dict(include_payments=True))

    def put(self, request, pk):
        booking = self._get(pk)
        if not booking:
            return err('Booking not found.', 404)
        if booking.status in ['checked_out', 'cancelled']:
            return err('Cannot edit a completed or cancelled booking.')
        data = parse_body(request)

        check_in = data.get('check_in_date', booking.check_in_date.isoformat())
        check_out = data.get('check_out_date', booking.check_out_date.isoformat())
        room_id = data.get('room', booking.room_id)

        if check_out <= check_in:
            return err('Check-out must be after check-in.')

        try:
            room = Room.objects.get(pk=room_id)
        except Room.DoesNotExist:
            return err('Room not found.')

        if not _check_room_availability(room, check_in, check_out, exclude_booking_id=pk):
            return err('Room is not available for the selected dates.')

        booking.room = room
        booking.check_in_date = check_in
        booking.check_out_date = check_out
        if 'num_guests' in data:
            booking.num_guests = int(data['num_guests'])
        if 'discount' in data:
            try:
                booking.discount = Decimal(str(data['discount']))
            except InvalidOperation:
                return err('Invalid discount.')
        if 'notes' in data:
            booking.notes = data['notes']

        num_nights = (date.fromisoformat(check_out) - date.fromisoformat(check_in)).days
        booking.total_amount = room.price_per_night * num_nights
        booking.save()
        return ok(booking.to_dict(include_payments=True))

    def delete(self, request, pk):
        booking = self._get(pk)
        if not booking:
            return err('Booking not found.', 404)
        if booking.status in ['checked_in']:
            return err('Cannot delete an active checked-in booking. Cancel it first.')
        booking.delete()
        return ok({'deleted': pk})


# ─── Booking Actions ───

@csrf_exempt
def booking_confirm(request, pk):
    if request.method != 'POST':
        return err('Method not allowed', 405)
    try:
        booking = Booking.objects.select_related('room').get(pk=pk)
    except Booking.DoesNotExist:
        return err('Booking not found.', 404)
    if booking.status != 'pending':
        return err('Only pending bookings can be confirmed.')
    booking.status = 'confirmed'
    booking.room.status = 'reserved'
    booking.room.save()
    booking.save()
    return ok(booking.to_dict())


@csrf_exempt
def booking_check_in(request, pk):
    if request.method != 'POST':
        return err('Method not allowed', 405)
    try:
        booking = Booking.objects.select_related('room').get(pk=pk)
    except Booking.DoesNotExist:
        return err('Booking not found.', 404)
    if booking.status not in ['confirmed', 'pending']:
        return err('Booking cannot be checked in at this stage.')
    booking.status = 'checked_in'
    booking.actual_check_in = timezone.now()
    booking.room.status = 'occupied'
    booking.room.save()
    booking.save()
    return ok(booking.to_dict())


@csrf_exempt
def booking_check_out(request, pk):
    if request.method != 'POST':
        return err('Method not allowed', 405)
    try:
        booking = Booking.objects.select_related('room').prefetch_related('payments').get(pk=pk)
    except Booking.DoesNotExist:
        return err('Booking not found.', 404)
    if booking.status != 'checked_in':
        return err('Booking is not currently checked in.')
    booking.status = 'checked_out'
    booking.actual_check_out = timezone.now()
    booking.room.status = 'available'
    booking.room.save()
    booking.save()
    return ok(booking.to_dict(include_payments=True))


@csrf_exempt
def booking_cancel(request, pk):
    if request.method != 'POST':
        return err('Method not allowed', 405)
    try:
        booking = Booking.objects.select_related('room').get(pk=pk)
    except Booking.DoesNotExist:
        return err('Booking not found.', 404)
    if booking.status in ['checked_out', 'cancelled']:
        return err('Booking cannot be cancelled.')
    booking.status = 'cancelled'
    if booking.room.status in ['occupied', 'reserved']:
        booking.room.status = 'available'
        booking.room.save()
    booking.save()
    return ok(booking.to_dict())


@csrf_exempt
def booking_invoice(request, pk):
    if request.method != 'GET':
        return err('Method not allowed', 405)
    try:
        booking = Booking.objects.select_related('guest', 'room', 'room__room_type').prefetch_related('payments').get(pk=pk)
    except Booking.DoesNotExist:
        return err('Booking not found.', 404)
    return ok({
        'booking_id': booking.id,
        'guest': booking.guest.to_dict(),
        'room': booking.room.to_dict(),
        'check_in_date': booking.check_in_date.isoformat(),
        'check_out_date': booking.check_out_date.isoformat(),
        'actual_check_in': booking.actual_check_in.isoformat() if booking.actual_check_in else None,
        'actual_check_out': booking.actual_check_out.isoformat() if booking.actual_check_out else None,
        'nights': booking.nights,
        'price_per_night': str(booking.room.price_per_night),
        'total_amount': str(booking.total_amount),
        'discount': str(booking.discount),
        'net_amount': str(booking.net_amount),
        'amount_paid': str(booking.amount_paid),
        'amount_due': str(booking.amount_due),
        'status': booking.status,
        'payment_status': booking.payment_status,
        'payments': [p.to_dict() for p in booking.payments.all()],
        'notes': booking.notes,
        'generated_at': timezone.now().isoformat(),
    })


# ─────────────────────────────────────────────
# Payments
# ─────────────────────────────────────────────

@method_decorator(csrf_exempt, name='dispatch')
class PaymentListView(View):

    def get(self, request):
        qs = Payment.objects.select_related('booking').order_by('-paid_at')
        booking_id = request.GET.get('booking')
        if booking_id:
            qs = qs.filter(booking_id=booking_id)
        items, meta = paginate(qs, request)
        return ok({'payments': [p.to_dict() for p in items], 'meta': meta})

    def post(self, request):
        data = parse_body(request)
        if not data.get('booking'):
            return err('booking is required.')
        try:
            booking = Booking.objects.prefetch_related('payments').get(pk=data['booking'])
        except Booking.DoesNotExist:
            return err('Booking not found.')
        if booking.status == 'cancelled':
            return err('Cannot add payment to a cancelled booking.')
        try:
            amount = Decimal(str(data.get('amount', 0)))
            if amount <= 0:
                raise ValueError
        except (InvalidOperation, ValueError):
            return err('Invalid amount. Must be greater than 0.')

        method = data.get('method', 'cash')
        if method not in dict(Payment.METHOD_CHOICES):
            return err('Invalid payment method.')

        payment = Payment.objects.create(
            booking=booking,
            amount=amount,
            method=method,
            status='completed',
            transaction_id=data.get('transaction_id', ''),
            notes=data.get('notes', ''),
        )
        booking.refresh_from_db()
        booking.refresh_payment_status()
        return ok(payment.to_dict(), status=201)


@method_decorator(csrf_exempt, name='dispatch')
class PaymentDetailView(View):

    def _get(self, pk):
        try:
            return Payment.objects.select_related('booking').get(pk=pk)
        except Payment.DoesNotExist:
            return None

    def get(self, request, pk):
        p = self._get(pk)
        if not p:
            return err('Payment not found.', 404)
        return ok(p.to_dict())

    def put(self, request, pk):
        """Only allow updating status to refunded, or editing notes/transaction_id"""
        p = self._get(pk)
        if not p:
            return err('Payment not found.', 404)
        data = parse_body(request)
        if 'status' in data:
            if data['status'] not in dict(Payment.STATUS_CHOICES):
                return err('Invalid status.')
            p.status = data['status']
        if 'notes' in data:
            p.notes = data['notes']
        if 'transaction_id' in data:
            p.transaction_id = data['transaction_id']
        p.save()
        p.booking.refresh_payment_status()
        return ok(p.to_dict())

    def delete(self, request, pk):
        p = self._get(pk)
        if not p:
            return err('Payment not found.', 404)
        booking = p.booking
        p.delete()
        booking.refresh_payment_status()
        return ok({'deleted': pk})


# ─────────────────────────────────────────────
# Expenses
# ─────────────────────────────────────────────

@method_decorator(csrf_exempt, name='dispatch')
class ExpenseListView(View):

    def get(self, request):
        qs = Expense.objects.order_by('-date')
        category = request.GET.get('category')
        month = request.GET.get('month')   # YYYY-MM
        if category:
            qs = qs.filter(category=category)
        if month:
            try:
                year, m = month.split('-')
                qs = qs.filter(date__year=int(year), date__month=int(m))
            except ValueError:
                return err('Invalid month format. Use YYYY-MM.')
        items, meta = paginate(qs, request)
        total = qs.aggregate(t=Sum('amount'))['t'] or Decimal('0')
        return ok({'expenses': [e.to_dict() for e in items], 'meta': meta, 'total': str(total)})

    def post(self, request):
        data = parse_body(request)
        required = ['category', 'description', 'amount']
        for field in required:
            if not data.get(field):
                return err(f'{field} is required.')
        if data['category'] not in dict(Expense.CATEGORY_CHOICES):
            return err('Invalid category.')
        try:
            amount = Decimal(str(data['amount']))
            if amount <= 0:
                raise ValueError
        except (InvalidOperation, ValueError):
            return err('Invalid amount.')
        expense = Expense.objects.create(
            category=data['category'],
            description=data['description'].strip(),
            amount=amount,
            date=data.get('date', date.today().isoformat()),
            notes=data.get('notes', ''),
        )
        return ok(expense.to_dict(), status=201)


@method_decorator(csrf_exempt, name='dispatch')
class ExpenseDetailView(View):

    def _get(self, pk):
        try:
            return Expense.objects.get(pk=pk)
        except Expense.DoesNotExist:
            return None

    def get(self, request, pk):
        e = self._get(pk)
        if not e:
            return err('Expense not found.', 404)
        return ok(e.to_dict())

    def put(self, request, pk):
        e = self._get(pk)
        if not e:
            return err('Expense not found.', 404)
        data = parse_body(request)
        if 'category' in data:
            if data['category'] not in dict(Expense.CATEGORY_CHOICES):
                return err('Invalid category.')
            e.category = data['category']
        if 'description' in data:
            e.description = data['description'].strip()
        if 'amount' in data:
            try:
                e.amount = Decimal(str(data['amount']))
            except InvalidOperation:
                return err('Invalid amount.')
        if 'date' in data:
            e.date = data['date']
        if 'notes' in data:
            e.notes = data['notes']
        e.save()
        return ok(e.to_dict())

    def delete(self, request, pk):
        e = self._get(pk)
        if not e:
            return err('Expense not found.', 404)
        e.delete()
        return ok({'deleted': pk})