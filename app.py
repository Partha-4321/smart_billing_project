from flask import Flask, render_template, request, jsonify, session, make_response
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import datetime
import csv, io

app = Flask(__name__)
app.secret_key = 'abcd1234'
CENT = Decimal('0.01')

def money(value):
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)

def parse_decimal(raw, label):
    try:
        value = Decimal(str(raw).strip())
    except (InvalidOperation, AttributeError, TypeError):
        raise ValueError(f'Enter a valid number for {label}.')
    if not value.is_finite():
        raise ValueError(f'{label} must be a finite number.')
    return value

def get_items():
    return session.get('items', [])

def calculate():
    items = get_items()
    subtotal = money(sum((money(Decimal(i['unit_price']) * int(i['quantity'])) for i in items), Decimal('0')))
    kind = session.get('discount_type', 'None')
    cashback_rate = parse_decimal(session.get('cashback_rate', '0'), 'cashback rate')
    if cashback_rate < 0 or cashback_rate > 100:
        raise ValueError('Cashback rate must be between 0 and 100.')
    discount = Decimal('0.00'); explanation = 'No discount selected'
    if kind != 'None':
        value = parse_decimal(session.get('discount_value', ''), 'discount rate or amount')
        if value < 0: raise ValueError('Discount cannot be negative.')
        if kind == 'Percentage' and value > 100: raise ValueError('Percentage discount must be between 0 and 100.')
        min_text = session.get('minimum_spend', '')
        minimum = parse_decimal(min_text, 'minimum spend') if min_text else Decimal('0')
        if minimum < 0: raise ValueError('Minimum spend cannot be negative.')
        cap_text = session.get('maximum_discount', '')
        cap = parse_decimal(cap_text, 'maximum discount') if cap_text else subtotal
        if cap < 0: raise ValueError('Maximum discount cannot be negative.')
        if subtotal < minimum:
            explanation = f'Minimum spend ₹{minimum:.2f} not reached'
        else:
            raw = subtotal * value / Decimal('100') if kind == 'Percentage' else value
            discount = money(min(raw, subtotal, cap))
            explanation = f'{value}% off' if kind == 'Percentage' else f'₹{value:.2f} off'
            if cap < subtotal: explanation += f' (capped at ₹{cap:.2f})'
    total = money(subtotal - discount)
    cashback = money(total * cashback_rate / Decimal('100'))
    return {'items': [{**i, 'unit_price': f"{Decimal(i['unit_price']):.2f}", 'line_total': f"{money(Decimal(i['unit_price']) * int(i['quantity'])):.2f}"} for i in items],
        'subtotal': f'{subtotal:.2f}', 'discount': f'{discount:.2f}', 'total': f'{total:.2f}', 'cashback': f'{cashback:.2f}', 'explanation': explanation}

def receipt_text(data):
    lines = ['SMART BILLING', '=' * 42, f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}", '', f"{'ITEM':<20} {'QTY':>4} {'PRICE':>8} {'TOTAL':>8}", '-' * 42]
    for item in data['items']:
        lines.append(f"{item['description'][:20]:<20} {int(item['quantity']):>4} {Decimal(item['unit_price']):>8.2f} {Decimal(item['line_total']):>8.2f}")
    lines += ['-' * 42, f"{'Subtotal':>32} {Decimal(data['subtotal']):>8.2f}", f"{'Discount':>32} {-Decimal(data['discount']):>8.2f}", f"{'Amount due':>32} {Decimal(data['total']):>8.2f}", f"{'Cashback earned':>32} {Decimal(data['cashback']):>8.2f}", '', f"Offer: {data['explanation']}", '', 'Thank you!']
    return '\n'.join(lines) + '\n'

@app.get('/')
def index():
    session.setdefault('items', []); session.setdefault('discount_type', 'None'); session.setdefault('discount_value', ''); session.setdefault('minimum_spend', ''); session.setdefault('maximum_discount', ''); session.setdefault('cashback_rate', '0')
    try: data = calculate()
    except ValueError as e: data = {'items': session['items'], 'subtotal':'0.00','discount':'0.00','total':'0.00','cashback':'0.00','explanation':str(e)}
    return render_template('index.html', data=data, settings={k:session.get(k,'') for k in ['discount_type','discount_value','minimum_spend','maximum_discount','cashback_rate']})

@app.post('/api/item')
def item_save():
    try:
        description = request.form.get('description','').strip()
        price = parse_decimal(request.form.get('unit_price',''), 'unit price')
        quantity = int(request.form.get('quantity',''))
        if not description: raise ValueError('Enter an item description.')
        if price < 0: raise ValueError('Unit price cannot be negative.')
        if quantity <= 0: raise ValueError('Quantity must be greater than zero.')
        item = {'description': description, 'unit_price': f'{money(price):.2f}', 'quantity': quantity}
        items = get_items(); idx = request.form.get('index','')
        if idx != '':
            idx = int(idx)
            if idx < 0 or idx >= len(items): raise ValueError('Selected item no longer exists.')
            items[idx] = item
        else: items.append(item)
        session['items'] = items
        return jsonify(ok=True, data=calculate())
    except (ValueError, TypeError) as e: return jsonify(ok=False, error=str(e)), 400

@app.post('/api/remove')
def remove_item():
    try:
        idx = int(request.form['index']); items = get_items()
        if idx < 0 or idx >= len(items): raise ValueError('Selected item no longer exists.')
        items.pop(idx); session['items'] = items
        return jsonify(ok=True, data=calculate())
    except (ValueError, KeyError) as e: return jsonify(ok=False, error=str(e)), 400

@app.post('/api/settings')
def settings():
    session['discount_type'] = request.form.get('discount_type', 'None')
    session['discount_value'] = request.form.get('discount_value', '').strip()
    session['minimum_spend'] = request.form.get('minimum_spend', '').strip()
    session['maximum_discount'] = request.form.get('maximum_discount', '').strip()
    session['cashback_rate'] = request.form.get('cashback_rate', '0').strip()
    try: return jsonify(ok=True, data=calculate())
    except ValueError as e: return jsonify(ok=False, error=str(e), data={'items':get_items()}), 400

@app.post('/api/reset')
def reset():
    session['items'] = []; session['discount_type'] = 'None'; session['discount_value']=''; session['minimum_spend']=''; session['maximum_discount']=''; session['cashback_rate']='0'
    return jsonify(ok=True, data=calculate())

@app.get('/export/txt')
def export_txt():
    data = calculate()
    if not data['items']: return 'Add at least one item before exporting.', 400
    response = make_response(receipt_text(data)); response.headers['Content-Type']='text/plain; charset=utf-8'; response.headers['Content-Disposition']='attachment; filename=smart_bill.txt'; return response

@app.get('/export/csv')
def export_csv():
    data = calculate()
    if not data['items']: return 'Add at least one item before exporting.', 400
    output = io.StringIO(); writer = csv.writer(output)
    writer.writerow(['Type','Description','Quantity','Unit price (INR)','Line total (INR)','Amount (INR)'])
    for i in data['items']: writer.writerow(['Item',i['description'],i['quantity'],i['unit_price'],i['line_total'],''])
    writer.writerow(['Subtotal','','','','',data['subtotal']]); writer.writerow(['Discount',data['explanation'],'','','',f"-{data['discount']}"]); writer.writerow(['Amount due','','','','',data['total']]); writer.writerow(['Cashback earned',f"{session.get('cashback_rate','0')}% of amount due",'','','',data['cashback']]); writer.writerow(['Created',datetime.now().isoformat(timespec='seconds')])
    response=make_response('\ufeff'+output.getvalue()); response.headers['Content-Type']='text/csv; charset=utf-8'; response.headers['Content-Disposition']='attachment; filename=smart_bill.csv'; return response

if __name__ == '__main__':
    app.run(debug=True)
