from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.db.models import Q
from PIL import Image
import os
import uuid

from demoekz_project.settings import BASE_DIR, STATICFILES_DIRS
from store.models import (
    Product, User as StoreUser, Order,
    Category, Manufacturer, Supplier
)

UPLOAD_DIR = os.path.join(STATICFILES_DIRS[0], 'uploads')


def get_store_user(request):
    """Получить StoreUser из Django Auth User."""
    if request.user.is_authenticated:
        try:
            return StoreUser.objects.get(login=request.user.username)
        except StoreUser.DoesNotExist:
            return None
    return None


def get_user_display(request):
    """Получить отображаемое имя пользователя или 'Гость'."""
    su = get_store_user(request)
    if su:
        return su.full_name
    if request.user.is_authenticated:
        return request.user.get_full_name() or request.user.username
    return 'Гость'


def _resize_photo(uploaded_file):
    """
    Сохраняет загруженное фото в UPLOAD_DIR, масштабируя до 300x200.
    Возвращает имя сохранённого файла.
    """
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    ext = os.path.splitext(uploaded_file.name)[1].lower() or '.jpg'
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)

    img = Image.open(uploaded_file)
    img = img.convert('RGB')
    img = img.resize((300, 200), Image.LANCZOS)
    fmt = 'JPEG' if ext in ('.jpg', '.jpeg') else 'PNG'
    img.save(filepath, fmt, quality=85)
    return filename


def _delete_photo_file(photo_name):
    """Удаляет файл фотографии с диска, если он существует."""
    if photo_name:
        path = os.path.join(UPLOAD_DIR, photo_name)
        if os.path.isfile(path):
            os.remove(path)


def _next_article():
    """
    Вычисляет следующий свободный артикул для автозаполнения.
    Ищет максимальный числовой артикул среди всех товаров
    (нечисловые артикулы вроде "I6MH89" игнорируются).
    """
    max_num = 0
    for art in Product.objects.values_list('article', flat=True):
        try:
            max_num = max(max_num, int(art))
        except (ValueError, TypeError):
            continue
    return str(max_num + 1)


# ──────────────────────────── Авторизация ────────────────────────────


def login_view(request):
    """Окно входа — первое, что видит пользователь."""
    if request.method == 'POST':
        login_value = request.POST.get('login', '').strip()
        password_value = request.POST.get('password', '').strip()

        if not login_value or not password_value:
            messages.error(request, 'Заполните оба поля: логин и пароль.')
        else:
            auth_user = authenticate(request, username=login_value, password=password_value)
            if auth_user is not None:
                login(request, auth_user)
                return redirect('product_list')
            else:
                messages.error(
                    request,
                    'Неверный логин или пароль. Проверьте введённые данные и попробуйте снова.'
                )

    return render(request, 'store/login.html', {'user_display': 'Гость'})


def logout_view(request):
    """Выход из системы."""
    logout(request)
    if request.session.session_key:
        request.session.delete()
    return redirect('login')


# ──────────────────────────── Товары ────────────────────────────


def product_list(request):
    """
    Список товаров с ролевым доступом.
    Гость и клиент — без фильтрации/поиска.
    Менеджер и администратор — поиск, сортировка, фильтр по категории и производителю.
    """
    store_user = get_store_user(request)
    role_id = store_user.role_id if store_user else 0

    # Параметры из URL сохраняются при совместном применении поиска/фильтра/сортировки
    search = request.GET.get('search', '').strip()
    sort_by = request.GET.get('sort', 'name')
    category_filter = request.GET.get('category', '')
    manufacturer_filter = request.GET.get('manufacturer', '')

    if role_id in (0, 3):
        products = Product.objects.all().select_related(
            'category', 'manufacturer', 'supplier'
        ).order_by('name')
    else:
        products = Product.objects.all().select_related(
            'category', 'manufacturer', 'supplier'
        )

        # Поиск по всем текстовым полям одновременно
        if search:
            products = products.filter(
                Q(name__icontains=search) |
                Q(article__icontains=search) |
                Q(description__icontains=search) |
                Q(number_measure__icontains=search) |
                Q(category__name__icontains=search) |
                Q(manufacturer__name__icontains=search) |
                Q(supplier__name__icontains=search)
            )

        # Фильтр по категории
        if category_filter:
            products = products.filter(category_id=category_filter)

        # Фильтр по производителю
        if manufacturer_filter:
            products = products.filter(manufacturer_id=manufacturer_filter)

        # Сортировка: возрастание и убывание по цене, скидке, количеству
        sort_fields = {
            'name': 'name',
            'price_asc': 'price',
            'price_desc': '-price',
            'discount_asc': 'discount',
            'discount_desc': '-discount',
            'quantity_asc': 'quantity',
            'quantity_desc': '-quantity',
        }
        if sort_by in sort_fields:
            products = products.order_by(sort_fields[sort_by])

    can_manage = role_id in (1, 2)
    can_admin = role_id == 1

    categories = None
    manufacturers = None
    if can_manage:
        categories = Category.objects.all().order_by('name')
        manufacturers = Manufacturer.objects.all().order_by('name')

    context = {
        'products': products,
        'user_display': get_user_display(request),
        'store_user': store_user,
        'role_id': role_id,
        'can_manage': can_manage,
        'can_admin': can_admin,
        'categories': categories,
        'manufacturers': manufacturers,
        'current_search': search,
        'current_sort': sort_by,
        'current_category': category_filter,
        'current_manufacturer': manufacturer_filter,
    }
    return render(request, 'store/product_list.html', context)


def product_create(request):
    """Добавление товара — только администратор."""
    store_user = get_store_user(request)
    if not store_user or store_user.role_id != 1:
        messages.error(request, 'Доступ запрещён. Только администратор может добавлять товары.')
        return redirect('product_list')

    saved = False

    if request.method == 'POST':
        article = request.POST.get('article', '').strip()
        name = request.POST.get('name', '').strip()
        price_raw = request.POST.get('price', '')
        photo_file = request.FILES.get('photo')

        try:
            if not article:
                raise ValueError('Артикул не может быть пустым.')
            if Product.objects.filter(article=article).exists():
                raise ValueError(
                    f'Товар с артикулом «{article}» уже существует. Укажите другой артикул.'
                )
            if not name:
                raise ValueError('Наименование товара не может быть пустым.')

            try:
                price = float(price_raw) if price_raw else 0.0
            except ValueError:
                raise ValueError('Цена должна быть числом, например: 150 или 150.50')
            if price < 0:
                raise ValueError('Цена не может быть отрицательной.')

            photo_name = ''
            if photo_file:
                photo_name = _resize_photo(photo_file)

            Product.objects.create(
                article=article,
                name=name,
                number_measure=request.POST.get('number_measure', 'шт.'),
                price=price,
                supplier_id=int(request.POST.get('supplier')),
                manufacturer_id=int(request.POST.get('manufacturer')),
                category_id=int(request.POST.get('category')),
                discount=float(request.POST.get('discount') or 0),
                quantity=int(request.POST.get('quantity') or 0),
                description=request.POST.get('description', '').strip(),
                photo=photo_name,
            )
            messages.success(request, f'Товар «{name}» (арт. {article}) успешно добавлен.')
            saved = True

        except ValueError as e:
            messages.error(request, str(e))

    categories = Category.objects.all().order_by('name')
    manufacturers = Manufacturer.objects.all().order_by('name')
    suppliers = Supplier.objects.all().order_by('name')
    next_art = _next_article()

    return render(request, 'store/product_form.html', {
        'categories': categories,
        'manufacturers': manufacturers,
        'suppliers': suppliers,
        'user_display': get_user_display(request),
        'store_user': store_user,
        'role_id': store_user.role_id,
        'is_edit': False,
        'next_article': next_art,
        'saved': saved,
    })


def product_edit(request, article):
    """Редактирование товара — только администратор."""
    store_user = get_store_user(request)
    if not store_user or store_user.role_id != 1:
        messages.error(request, 'Доступ запрещён. Только администратор может редактировать товары.')
        return redirect('product_list')

    product = get_object_or_404(Product, article=article)
    saved = False

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        price_raw = request.POST.get('price', '')
        photo_file = request.FILES.get('photo')

        try:
            if not name:
                raise ValueError('Наименование товара не может быть пустым.')

            try:
                price = float(price_raw) if price_raw else 0.0
            except ValueError:
                raise ValueError('Цена должна быть числом, например: 150 или 150.50')
            if price < 0:
                raise ValueError('Цена не может быть отрицательной.')

            discount = float(request.POST.get('discount') or 0)
            if discount < 0:
                raise ValueError('Скидка не может быть отрицательной.')

            quantity = int(request.POST.get('quantity') or 0)
            if quantity < 0:
                raise ValueError('Количество на складе не может быть отрицательным.')

            # Обработка загрузки нового фото: старое удаляется с диска
            if photo_file:
                old_photo = product.photo
                new_photo = _resize_photo(photo_file)
                _delete_photo_file(old_photo)
                product.photo = new_photo

            product.name = name
            product.number_measure = request.POST.get('number_measure', 'шт.')
            product.price = price
            product.supplier_id = int(request.POST.get('supplier'))
            product.manufacturer_id = int(request.POST.get('manufacturer'))
            product.category_id = int(request.POST.get('category'))
            product.discount = discount
            product.quantity = quantity
            product.description = request.POST.get('description', '').strip()
            product.save()

            messages.success(request, f'Товар «{name}» (арт. {article}) успешно обновлён.')
            saved = True

        except ValueError as e:
            messages.error(request, str(e))

    categories = Category.objects.all().order_by('name')
    manufacturers = Manufacturer.objects.all().order_by('name')
    suppliers = Supplier.objects.all().order_by('name')

    return render(request, 'store/product_form.html', {
        'product': product,
        'categories': categories,
        'manufacturers': manufacturers,
        'suppliers': suppliers,
        'user_display': get_user_display(request),
        'store_user': store_user,
        'role_id': store_user.role_id,
        'is_edit': True,
        'saved': saved,
    })


def product_delete(request, article):
    """
    Удаление товара — только администратор.
    Товар, присутствующий в заказе, удалить нельзя.
    """
    store_user = get_store_user(request)
    if not store_user or store_user.role_id != 1:
        messages.error(request, 'Доступ запрещён.')
        return redirect('product_list')

    product = get_object_or_404(Product, article=article)

    # Нельзя удалить товар, на который есть ссылки в заказах
    if Order.objects.filter(product=product).exists():
        messages.warning(
            request,
            f'Невозможно удалить товар «{product.name}» (арт. {article}): '
            f'он присутствует в заказах. Сначала удалите связанные заказы.'
        )
        return redirect('product_list')

    product_name = product.name
    _delete_photo_file(product.photo)
    product.delete()
    messages.success(request, f'Товар «{product_name}» (арт. {article}) удалён.')
    return redirect('product_list')


# ──────────────────────────── Заказы ────────────────────────────


def order_list(request):
    """Список заказов — менеджер видит свои, администратор видит все."""
    store_user = get_store_user(request)
    if not store_user:
        return redirect('login')

    role_id = store_user.role_id
    if role_id not in (1, 2):
        messages.error(request, 'Доступ запрещён. Просмотр заказов доступен только менеджеру и администратору.')
        return redirect('product_list')

    if role_id == 1:
        orders = Order.objects.all().select_related('user', 'product').order_by('-order_date')
    else:
        orders = Order.objects.filter(user=store_user).select_related('user', 'product').order_by('-order_date')

    context = {
        'orders': orders,
        'user_display': get_user_display(request),
        'store_user': store_user,
        'role_id': role_id,
    }
    return render(request, 'store/order_list.html', context)


def order_create(request):
    """Создание заказа — любой авторизованный пользователь."""
    store_user = get_store_user(request)
    if not store_user:
        return redirect('login')

    if request.method == 'POST':
        product_article = request.POST.get('product_article', '').strip()
        client_id = request.POST.get('client_id', '').strip()
        quantity_raw = request.POST.get('quantity', '0')
        status = request.POST.get('status', 'new')
        pickup_address = request.POST.get('pickup_address', '').strip()
        delivery_date_raw = request.POST.get('delivery_date', '').strip()

        try:
            if not product_article:
                raise ValueError('Выберите товар.')

            if not client_id:
                raise ValueError('Выберите клиента.')
            try:
                client = StoreUser.objects.get(id=int(client_id))
            except (StoreUser.DoesNotExist, ValueError):
                raise ValueError('Выбранный клиент не найден.')

            product = Product.objects.get(article=product_article)

            try:
                qty = int(quantity_raw)
            except ValueError:
                raise ValueError('Количество должно быть целым положительным числом.')
            if qty <= 0:
                raise ValueError('Количество должно быть больше нуля.')

            # Парсинг даты выдачи (необязательное поле)
            delivery_date = None
            if delivery_date_raw:
                try:
                    from datetime import datetime
                    delivery_date = datetime.fromisoformat(delivery_date_raw)
                except ValueError:
                    raise ValueError('Некорректный формат даты выдачи.')

            Order.objects.create(
                user=client,
                product=product,
                quantity=qty,
                status=status,
                pickup_address=pickup_address,
                delivery_date=delivery_date
            )
            messages.success(request, f'Заказ на «{product.name}» ({qty} шт.) для клиента {client.full_name} успешно создан.')
            return redirect('order_list')

        except Product.DoesNotExist:
            messages.error(request, 'Выбранный товар не найден в базе данных. Возможно, он был удалён.')
        except ValueError as e:
            messages.error(request, str(e))

    products = Product.objects.all().order_by('name')
    users = StoreUser.objects.all().order_by('last_name')
    from datetime import datetime
    current_datetime = datetime.now().strftime('%Y-%m-%dT%H:%M')
    return render(request, 'store/order_create.html', {
        'products': products,
        'users': users,
        'current_datetime': current_datetime,
        'user_display': get_user_display(request),
        'store_user': store_user,
        'role_id': store_user.role_id,
    })


def order_edit(request, order_id):
    """Редактирование заказа — только администратор."""
    store_user = get_store_user(request)
    if not store_user or store_user.role_id != 1:
        messages.error(request, 'Доступ запрещён. Только администратор может редактировать заказы.')
        return redirect('product_list')

    order = get_object_or_404(Order, id=order_id)

    if request.method == 'POST':
        product_article = request.POST.get('product_article', '').strip()
        quantity_raw = request.POST.get('quantity', '1')

        try:
            if not product_article:
                raise ValueError('Выберите товар.')

            product = Product.objects.get(article=product_article)

            try:
                qty = int(quantity_raw)
            except ValueError:
                raise ValueError('Количество должно быть целым положительным числом.')
            if qty <= 0:
                raise ValueError('Количество должно быть больше нуля.')

            order.product = product
            order.quantity = qty
            order.save()
            messages.success(request, f'Заказ #{order_id} успешно обновлён.')
            return redirect('order_list')

        except Product.DoesNotExist:
            messages.error(request, 'Выбранный товар не найден.')
        except ValueError as e:
            messages.error(request, str(e))

    products = Product.objects.all().order_by('name')
    return render(request, 'store/order_edit.html', {
        'order': order,
        'products': products,
        'user_display': get_user_display(request),
        'store_user': store_user,
        'role_id': store_user.role_id,
    })


def order_delete(request, order_id):
    """Удаление заказа — только администратор."""
    store_user = get_store_user(request)
    if not store_user or store_user.role_id != 1:
        messages.error(request, 'Доступ запрещён. Только администратор может удалять заказы.')
        return redirect('product_list')

    order = get_object_or_404(Order, id=order_id)
    order.delete()
    messages.success(request, f'Заказ #{order_id} удалён.')
    return redirect('order_list')
