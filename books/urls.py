from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('books/', views.book_list, name='book_list'),
    path('books/new/', views.book_create, name='book_create'),
    path('books/<int:book_id>/inquire/', views.book_inquiry, name='book_inquiry'),
    path('inquiries/received/', views.received_inquiries, name='received_inquiries'),
    path('inquiries/sent/', views.my_inquiries, name='my_inquiries'),
    path(
        'inquiries/<int:inquiry_id>/respond/<str:status>/',
        views.respond_to_inquiry,
        name='respond_to_inquiry',
    ),
    path('books/<int:book_id>/edit/', views.book_update, name='book_update'),
    path('books/<int:book_id>/delete/', views.book_delete, name='book_delete'),
    path('signup/', views.user_signup, name='signup'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),
    path('profile/', views.user_profile, name='profile'),
]
