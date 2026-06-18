import pytest
from django.test import Client
from store.models import Product, Order, User as StoreUser, Category, Manufacturer, Supplier


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Фикстуры
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.fixture
def http_client():
    return Client()


@pytest.fixture
def admin_user():
    return StoreUser.objects.filter(role_id=1).first()


@pytest.fixture
def manager_user():
    return StoreUser.objects.filter(role_id=2).first()


@pytest.fixture
def regular_user():
    return StoreUser.objects.filter(role_id=3).first()


def login_as(client, user):
    """Вспомогательная функция: авторизует клиента."""
    client.post('/login/', {'login': user.login, 'password': user.password})


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ГОСТЬ
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.django_db(transaction=True)
class TestGuest:

    def test_login_page_loads(self, http_client):
        """Тест 1: Страница входа загружается для гостя."""
        response = http_client.get('/login/')
        assert response.status_code == 200
        assert 'Вход в систему' in response.content.decode('utf-8')

    def test_login_with_valid_credentials(self, http_client, admin_user):
        """Тест 2: Вход с корректными данными."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        response = http_client.post('/login/', {
            'login': admin_user.login,
            'password': admin_user.password,
        })
        assert response.status_code == 302
        assert response.url == '/products/'

    def test_login_with_invalid_credentials(self, http_client):
        """Тест 3: Вход с некорректными данными — отображается ошибка."""
        response = http_client.post('/login/', {
            'login': 'nonexistent@email.com',
            'password': 'wrongpassword',
        })
        # Остаёмся на странице входа
        assert response.status_code == 200

    def test_guest_redirect_to_login(self, http_client):
        """Тест 4: Корневой URL перенаправляет на страницу входа."""
        response = http_client.get('/')
        assert response.status_code in (200, 302)

    def test_guest_cannot_access_orders(self, http_client):
        """Тест 5: Неавторизованный пользователь не может открыть заказы."""
        response = http_client.get('/orders/')
        assert response.status_code == 302
        assert response.url == '/login/'


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# АВТОРИЗОВАННЫЙ КЛИЕНТ
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.django_db(transaction=True)
class TestRegularUser:



    def test_client_cannot_access_orders(self, http_client, regular_user):
        """Тест 7: Клиент не может просматривать заказы."""
        if not regular_user:
            pytest.skip('Нет клиента в БД')
        login_as(http_client, regular_user)
        response = http_client.get('/orders/')
        assert response.status_code == 302

    def test_client_cannot_create_product(self, http_client, regular_user):
        """Тест 8: Клиент не может добавлять товары."""
        if not regular_user:
            pytest.skip('Нет клиента в БД')
        login_as(http_client, regular_user)
        response = http_client.get('/products/create/')
        assert response.status_code == 302


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# МЕНЕДЖЕР
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.django_db(transaction=True)
class TestManager:

    def test_manager_sees_filters(self, http_client, manager_user):
        """Тест 9: Менеджер видит панель фильтрации и поиска."""
        if not manager_user:
            pytest.skip('Нет менеджера в БД')
        login_as(http_client, manager_user)
        response = http_client.get('/products/')
        assert response.status_code == 200
        content = response.content.decode('utf-8')
        assert 'filters-bar' in content
        assert 'searchInput' in content

    def test_manager_search(self, http_client, manager_user):
        """Тест 10: Поиск товаров менеджером."""
        if not manager_user:
            pytest.skip('Нет менеджера в БД')
        login_as(http_client, manager_user)
        response = http_client.get('/products/', {'search': 'Валик'})
        assert response.status_code == 200

    def test_manager_filter_by_manufacturer(self, http_client, manager_user):
        """Тест 11: Фильтрация по производителю."""
        if not manager_user:
            pytest.skip('Нет менеджера в БД')
        login_as(http_client, manager_user)
        m = Manufacturer.objects.first()
        if not m:
            pytest.skip('Нет производителей в БД')
        response = http_client.get('/products/', {'manufacturer': str(m.id)})
        assert response.status_code == 200

    def test_manager_sort_by_price(self, http_client, manager_user):
        """Тест 12: Сортировка по цене (возрастание)."""
        if not manager_user:
            pytest.skip('Нет менеджера в БД')
        login_as(http_client, manager_user)
        response = http_client.get('/products/', {'sort': 'price_asc'})
        assert response.status_code == 200

    def test_manager_view_own_orders(self, http_client, manager_user):
        """Тест 13: Менеджер видит свои заказы."""
        if not manager_user:
            pytest.skip('Нет менеджера в БД')
        login_as(http_client, manager_user)
        response = http_client.get('/orders/')
        assert response.status_code == 200
        assert 'Заказы' in response.content.decode('utf-8')

    def test_manager_cannot_create_product(self, http_client, manager_user):
        """Тест 14: Менеджер не может добавлять товары."""
        if not manager_user:
            pytest.skip('Нет менеджера в БД')
        login_as(http_client, manager_user)
        response = http_client.get('/products/create/')
        assert response.status_code == 302


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# АДМИНИСТРАТОР
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


@pytest.mark.django_db(transaction=True)
class TestAdmin:

    def test_admin_sees_add_product_button(self, http_client, admin_user):
        """Тест 15: Админ видит кнопку «Добавить товар»."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)
        response = http_client.get('/products/')
        assert response.status_code == 200
        assert 'Добавить товар' in response.content.decode('utf-8')

    def test_admin_can_open_create_form(self, http_client, admin_user):
        """Тест 16: Админ может открыть форму добавления товара."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)
        response = http_client.get('/products/create/')
        assert response.status_code == 200
        assert 'Добавление товара' in response.content.decode('utf-8')



    def test_admin_cannot_create_negative_price(self, http_client, admin_user):
        """Тест 18: Товар с отрицательной ценой не создаётся."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)

        category = Category.objects.first()
        manufacturer = Manufacturer.objects.first()
        supplier = Supplier.objects.first()
        if not all([category, manufacturer, supplier]):
            pytest.skip('Нет данных для FK')

        test_article = 'PYTEST_NEG'
        Product.objects.filter(article=test_article).delete()

        http_client.post('/products/create/', {
            'article': test_article,
            'name': 'Тест отрицательной цены',
            'number_measure': 'шт.',
            'price': '-100',
            'supplier': supplier.id,
            'manufacturer': manufacturer.id,
            'category': category.id,
            'discount': '0',
            'quantity': '10',
            'description': '',
        })
        assert not Product.objects.filter(article=test_article).exists()

    def test_admin_view_all_orders(self, http_client, admin_user):
        """Тест 19: Админ видит все заказы."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)
        response = http_client.get('/orders/')
        assert response.status_code == 200
        assert 'Заказы' in response.content.decode('utf-8')

    def test_admin_edit_order(self, http_client, admin_user):
        """Тест 20: Админ редактирует заказ."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)

        order = Order.objects.first()
        if not order:
            pytest.skip('Нет заказов в БД')

        original_qty = order.quantity
        new_qty = original_qty + 5

        response = http_client.post(f'/orders/edit/{order.id}/', {
            'product_article': order.product.article,
            'quantity': new_qty,
        })
        assert response.status_code == 302
        order.refresh_from_db()
        assert order.quantity == new_qty

        order.quantity = original_qty
        order.save()

    def test_admin_cannot_delete_product_in_order(self, http_client, admin_user):
        """Тест 21: Нельзя удалить товар, присутствующий в заказе."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)

        order = Order.objects.first()
        if not order:
            pytest.skip('Нет заказов в БД')

        product = order.product
        http_client.get(f'/products/delete/{product.article}/')
        assert Product.objects.filter(article=product.article).exists()

    def test_admin_create_order_with_client(self, http_client, admin_user):
        """Тест 22: Админ создаёт заказ с выбором клиента."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)

        product = Product.objects.first()
        client_user = StoreUser.objects.filter(role_id=3).first()
        if not product or not client_user:
            pytest.skip('Нет товаров или клиентов в БД')

        orders_before = Order.objects.count()
        response = http_client.post('/orders/create/', {
            'product_article': product.article,
            'client_id': client_user.id,
            'quantity': '3',
            'status': 'new',
            'pickup_address': 'г. Москва, ул. Тестовая, д. 1',
            'delivery_date': '',
        })
        assert response.status_code == 302
        assert Order.objects.count() == orders_before + 1

        new_order = Order.objects.latest('id')
        assert new_order.user_id == client_user.id
        new_order.delete()

    def test_admin_delete_order(self, http_client, admin_user):
        """Тест 23: Админ удаляет заказ."""
        if not admin_user:
            pytest.skip('Нет администратора в БД')
        login_as(http_client, admin_user)

        product = Product.objects.first()
        if not product:
            pytest.skip('Нет товаров в БД')

        order = Order.objects.create(
            user=admin_user, product=product, quantity=1,
            status='new', pickup_address='Тест',
        )
        order_id = order.id
        response = http_client.get(f'/orders/delete/{order_id}/')
        assert response.status_code == 302
        assert not Order.objects.filter(id=order_id).exists()

