# urls.py

from django.urls import path
from . import views

urlpatterns = [

    path('dashboard/',views.dashboard,name='dashboard'),
    path('room-categories/',views.room_categories,name='room_categories'),
    path('add-room-category/',views.add_room_category,name='add_room_category'),
    path('edit-room-category/<int:id>/',views.edit_room_category,name='edit_room_category'),
    path('delete-room-category/<int:id>/',views.delete_room_category,name='delete_room_category'),
    path('rooms/',views.rooms,name='rooms'),
    path('add-room/',views.add_room,name='add_room'),
    path('edit-room/<int:id>/',views.edit_room,name='edit_room'),
    path('delete-room/<int:id>/',views.delete_room,name='delete_room'),
    path('instant-booking/',views.instant_booking,name='instant_booking'),
    path('pre-booking/',views.pre_booking,name='pre_booking'),
    path('bookings/',views.bookings,name='bookings'),
    path('check-in/<int:id>/',views.check_in_guest,name='check_in_guest'),
    path('check-out/<int:id>/',views.check_out_guest,name='check_out_guest'),
    path('payment/',views.payment_view,name='payment'),
    path('withdrawal/',views.withdrawal_view,name='withdrawal'),
    path('daily-income/',views.daily_income,name='daily_income'),
    path('bookings-by-date/',views.bookings_by_date,name='bookings_by_date'),



]