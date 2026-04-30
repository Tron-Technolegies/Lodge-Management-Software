from django.urls import path
from . import views

urlpatterns = [
    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Room Types
    path('room-types/', views.RoomTypeListView.as_view(), name='room-type-list'),
    path('room-types/<int:pk>/', views.RoomTypeDetailView.as_view(), name='room-type-detail'),

    # Rooms
    path('rooms/', views.RoomListView.as_view(), name='room-list'),
    path('rooms/<int:pk>/', views.RoomDetailView.as_view(), name='room-detail'),

    # Guests
    path('guests/', views.GuestListView.as_view(), name='guest-list'),
    path('guests/<int:pk>/', views.GuestDetailView.as_view(), name='guest-detail'),

    # Bookings
    path('bookings/', views.BookingListView.as_view(), name='booking-list'),
    path('bookings/<int:pk>/', views.BookingDetailView.as_view(), name='booking-detail'),
    path('bookings/<int:pk>/confirm/', views.booking_confirm, name='booking-confirm'),
    path('bookings/<int:pk>/check-in/', views.booking_check_in, name='booking-check-in'),
    path('bookings/<int:pk>/check-out/', views.booking_check_out, name='booking-check-out'),
    path('bookings/<int:pk>/cancel/', views.booking_cancel, name='booking-cancel'),
    path('bookings/<int:pk>/invoice/', views.booking_invoice, name='booking-invoice'),

    # Payments
    path('payments/', views.PaymentListView.as_view(), name='payment-list'),
    path('payments/<int:pk>/', views.PaymentDetailView.as_view(), name='payment-detail'),

    # Expenses
    path('expenses/', views.ExpenseListView.as_view(), name='expense-list'),
    path('expenses/<int:pk>/', views.ExpenseDetailView.as_view(), name='expense-detail'),
]