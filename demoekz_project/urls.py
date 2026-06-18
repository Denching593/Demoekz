from django.contrib import admin
from django.urls import path
from store import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.login_view, name='login'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('products/', views.product_list, name='product_list'),
    # CRUD товаров (только админ)
    path('products/create/', views.product_create, name='product_create'),
    path('products/edit/<str:article>/', views.product_edit, name='product_edit'),
    path('products/delete/<str:article>/', views.product_delete, name='product_delete'),
    # Заказы
    path('orders/', views.order_list, name='order_list'),
    path('orders/create/', views.order_create, name='order_create'),
    path('orders/delete/<int:order_id>/', views.order_delete, name='order_delete'),
    path('orders/edit/<int:order_id>/', views.order_edit, name='order_edit'),
]
