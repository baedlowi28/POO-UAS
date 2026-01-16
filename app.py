from flask import Flask, render_template
import requests
from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import requests
import json
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'secret_key_untuk_session'  # Ganti dengan kunci rahasia

# Inisialisasi keranjang di session
@app.before_request
def init_cart():
    if 'cart' not in session:
        session['cart'] = {}
    if 'cart_total' not in session:
        session['cart_total'] = 0
    if 'cart_count' not in session:
        session['cart_count'] = 0

# Route untuk halaman utama
@app.route('/')
def index():
    # Mengambil kata kunci dari URL (misal: ?search=beauty)
    search_query = request.args.get('search', '').lower()
    
    response = requests.get('https://dummyjson.com/products?limit=100')
    data = response.json()
    products = data['products']

    # Logika Filter
    if search_query:
        # Menyaring produk yang judul atau kategorinya mengandung kata kunci
        products = [p for p in products if search_query in p['title'].lower() or search_query in p['category'].lower()]
        
    return render_template('index.html', products=products, search_query=search_query)

# Route untuk detail produk
@app.route('/product/<int:id>')
def product_detail(id):
    response = requests.get(f'https://dummyjson.com/products/{id}')
    product = response.json()
    return render_template('detail.html', product=product)

# ========== KERANJANG BELANJA ==========

# API: Tambah produk ke keranjang
@app.route('/api/cart/add', methods=['POST'])
def add_to_cart():
    data = request.get_json()
    product_id = str(data['product_id'])
    quantity = int(data['quantity'])
    
    # Ambil detail produk dari API
    response = requests.get(f'https://dummyjson.com/products/{product_id}')
    product = response.json()
    
    cart = session.get('cart', {})
    
    if product_id in cart:
        # Update quantity jika produk sudah ada
        cart[product_id]['quantity'] += quantity
    else:
        # Tambah produk baru ke keranjang
        cart[product_id] = {
            'id': product_id,
            'title': product['title'],
            'price': product['price'],
            'quantity': quantity,
            'image': product['images'][0] if product['images'] else '',
            'category': product['category'],
            'stock': product['stock']
        }
    
    # Update session
    session['cart'] = cart
    session['cart_count'] = sum(item['quantity'] for item in cart.values())
    session['cart_total'] = sum(item['price'] * item['quantity'] for item in cart.values())

    # Tambahkan baris ini sebelum return jsonify agar session tersimpan permanen
    session.modified = True
    
    return jsonify({
        'success': True,
        'cart_count': session['cart_count'],
        'cart_total': session['cart_total']
    })

# API: Update quantity produk di keranjang
@app.route('/api/cart/update', methods=['POST'])
def update_cart():
    data = request.get_json()
    product_id = str(data.get('product_id'))
    quantity = int(data.get('quantity'))
    cart = session.get('cart', {})
    
    if product_id in cart:
        # Update hanya jumlahnya saja, jangan hapus data lainnya
        cart[product_id]['quantity'] = quantity 
        
        # Hitung ulang total
        session['cart'] = cart
        session['cart_total'] = sum(item['price'] * item['quantity'] for item in cart.values())
        session['cart_count'] = sum(item['quantity'] for item in cart.values())
        session.modified = True
        return jsonify({'success': True})
    return jsonify({'success': False}), 404

# API: Hapus produk dari keranjang
@app.route('/api/cart/remove/<product_id>', methods=['DELETE'])
def remove_from_cart(product_id):
    cart = session.get('cart', {})
    if product_id in cart:
        del cart[product_id]
        session['cart'] = cart
        return jsonify({'success': True})
    return jsonify({'success': False}), 404

@app.route('/api/cart/clear', methods=['DELETE'])
def clear_cart():
    session.pop('cart', None)
    return jsonify({'success': True})

# Halaman keranjang
@app.route('/cart')
def cart_page():
    cart = session.get('cart', {})
    cart_items = list(cart.values())
    
    # Hitung ulang secara akurat di server
    cart_total = sum(item['price'] * item['quantity'] for item in cart_items)
    tax = cart_total * 0.10
    shipping = 0 if cart_total > 50 else 5.00
    grand_total = cart_total + tax + shipping
    
    # Update session agar sinkron
    session['cart_total'] = cart_total
    session['cart_count'] = sum(item['quantity'] for item in cart_items)
    
    return render_template('cart.html', 
                         cart_items=cart_items, 
                         cart_total=cart_total,
                         tax=tax,
                         shipping=shipping,
                         grand_total=grand_total, # Kirim grand_total ke HTML
                         cart_count=session['cart_count'])

# ========== CHECKOUT ==========

# Halaman checkout
@app.route('/checkout')
def checkout_page():
    cart = session.get('cart', {})
    
    if not cart:
        return redirect(url_for('cart_page'))
    
    cart_items = list(cart.values())
    cart_total = session.get('cart_total', 0)
    cart_count = session.get('cart_count', 0)
    
    # Hitung ongkir (contoh sederhana)
    shipping_cost = 5.00 if cart_total > 50 else 10.00
    tax = cart_total * 0.10  # Pajak 10%
    grand_total = cart_total + shipping_cost + tax
    
    return render_template('checkout.html',
                         cart_items=cart_items,
                         cart_total=cart_total,
                         cart_count=cart_count,
                         shipping_cost=shipping_cost,
                         tax=tax,
                         grand_total=grand_total)

# Proses checkout
@app.route('/checkout/process', methods=['POST'])
def process_checkout():
    data = request.form
    
    # Ambil nilai subtotal dari session (sudah dalam bentuk angka dari API)
    subtotal = session.get('cart_total', 0) 
    
    # Ambil nilai tax dan shipping dari form checkout.html
    # Pastikan di checkout.html input name-nya adalah 'tax' dan 'shipping_cost'
    shipping = float(data.get('shipping_cost', 0))
    tax = float(data.get('tax', 0))
    
    # Hitung total akhir
    total_price = subtotal + shipping + tax

    order = {
        'order_id': f"ORD-{datetime.now().strftime('%Y%m%d-%H%M%S')}",
        'customer': {
            'name': data.get('name'),
            'email': data.get('email'),
            'phone': data.get('phone'),
            'address': data.get('address')
        },
        'items': list(session.get('cart', {}).values()),
        'subtotal': subtotal,
        'shipping': shipping,
        'tax': tax,
        'total_price': total_price, # Gunakan hasil perhitungan di atas
        'payment_method': data.get('payment_method'),
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    session['last_order'] = order
    
    # Kosongkan keranjang
    session['cart'] = {}
    session['cart_count'] = 0
    session['cart_total'] = 0
    session.modified = True
    
    return redirect(url_for('order_confirmation', order_id=order['order_id']))

# Halaman konfirmasi order
@app.route('/order/confirmation/<order_id>')
def order_confirmation(order_id):
    order = session.get('last_order', {})
    
    if order.get('order_id') != order_id:
        return redirect(url_for('index'))
    
    return render_template('order_confirmation.html', order=order)

if __name__ == '__main__':
    app.run(debug=True)