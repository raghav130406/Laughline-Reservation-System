from flask import Flask, render_template, request, redirect, session, flash, url_for

import pymysql

app = Flask("LaughLine")

app.secret_key = 'supersecretkey'  # needed for session storage

# Database connection
conn = pymysql.connect(
    host='localhost',
    user='root',
    password='Raghav@1304',
    database='srs'
)
cursor = conn.cursor()


from flask import Flask, render_template, request, redirect, session, flash, url_for

@app.route('/')
def home():
    print("Session contents:", session)  # 🧠 DEBUG LINE — shows what’s stored

    user = session.get('user')
    if not user:
        print("User not logged in — redirecting to /login")
        flash("Please log in first to continue!", "warning")
        return redirect(url_for('login'))

    print("User logged in:", user)
    cursor.execute("SELECT show_id, title FROM shows;")
    shows = cursor.fetchall()
    return render_template('index.html', shows=shows)




@app.route('/comedians')
def comedians():
    cursor.execute("SELECT name, bio, rating FROM comedians;")
    comedians = cursor.fetchall()
    return render_template('comedians.html', comedians=comedians)


# 🎟️ Book tickets page
@app.route('/book/<int:show_id>', methods=['GET', 'POST'])
def book(show_id):
    if request.method == 'POST':
        timing_id = request.form.get('timing_id')
        selected_seats = request.form.get('seats').split(',')

        if not selected_seats:
            return "No seats selected!"

        customer_id = 1  # Temporary static customer

        try:
            # Create reservation
            cursor.execute("""
                INSERT INTO reservations (customer_id, timing_id, status)
                VALUES (%s, %s, 'Confirmed')
            """, (customer_id, timing_id))
            conn.commit()
            reservation_id = cursor.lastrowid
            session['reservation_id'] = reservation_id


            # Link each seat and mark reserved
            total_amount = 0
            for seat_id in selected_seats:
                cursor.execute("""
                    INSERT INTO reservationseats (reservation_id, seat_id)
                    VALUES (%s, %s)
                """, (reservation_id, seat_id))
                cursor.execute("UPDATE seats SET status='Reserved' WHERE seat_id=%s", (seat_id,))
                cursor.execute("SELECT price FROM seats WHERE seat_id=%s", (seat_id,))
                total_amount += cursor.fetchone()[0]

            # Record payment as Pending initially
            cursor.execute("""
                INSERT INTO payments (reservation_id, amount, payment_method, payment_status, payment_date)
                VALUES (%s, %s, 'UPI', 'Pending', NOW())
            """, (reservation_id, total_amount))
            conn.commit()

            # Get show name for redirect
            cursor.execute("SELECT title FROM shows WHERE show_id=%s", (show_id,))
            show_name = cursor.fetchone()[0]

            session['show_name'] = show_name
            session['amount'] = total_amount
            session['reservation_id'] = reservation_id


            return redirect(url_for('payment', show_name=show_name, amount=total_amount))

        except Exception as e:
            conn.rollback()
            return f"Database Error: {e}"

    # GET part (same as before)
    cursor.execute("SELECT timing_id, show_date, start_time, end_time FROM showtimings WHERE show_id=%s", (show_id,))
    timings = cursor.fetchall()

    timing_id = request.args.get('timing_id')
    seats = []
    if timing_id:
        cursor.execute("""
            SELECT seat_id, seat_number, seat_type, status, price 
            FROM seats WHERE timing_id=%s
        """, (timing_id,))
        seats = cursor.fetchall()

    return render_template('book.html', show_id=show_id, timings=timings, seats=seats)


# 💳 Payment screen
from flask import flash  # make sure this import exists

@app.route('/success')
def success():
    show_name = session.get('show_name', 'Unknown Show')
    amount = session.get('amount', 0)
    reservation_id = session.get('reservation_id', None)

    if not reservation_id:
        return "Error: Reservation not found in session."

    try:
        cursor.execute("""
            UPDATE payments 
            SET payment_status = 'Completed'
            WHERE reservation_id = %s
        """, (reservation_id,))
        conn.commit()

        # ✅ Show success message once redirected
        flash(f"✅ Payment Successful for {show_name}! Amount Paid: ₹{amount}", "success")

        return redirect(url_for('my_reservations'))

    except Exception as e:
        conn.rollback()
        return f"Database Error: {e}"

@app.route('/payment')
def payment():
    amount = request.args.get('amount')
    show_name = request.args.get('show_name')
    return render_template('payment.html', amount=amount, show_name=show_name)






# 🎫 View all reservations for the sample customer
@app.route('/myreservations')
def my_reservations():
    customer_id = 1
    try:
        # ✅ Ensure connection always refreshed (forces MySQL to see latest commits)
        conn.ping(reconnect=True)
        conn.commit()

        query = '''
            SELECT 
                sh.title AS show_name,
                st.show_date,
                st.start_time,
                st.end_time,
                GROUP_CONCAT(DISTINCT se.seat_number ORDER BY se.seat_number SEPARATOR ', ') AS seats,
                MAX(p.amount) AS amount,
                MAX(p.payment_status) AS payment_status
            FROM reservations r
            JOIN showtimings st ON r.timing_id = st.timing_id
            JOIN shows sh ON st.show_id = sh.show_id
            JOIN reservationseats rs ON r.reservation_id = rs.reservation_id
            JOIN seats se ON rs.seat_id = se.seat_id
            JOIN payments p ON r.reservation_id = p.reservation_id
            WHERE r.customer_id = %s
            GROUP BY r.reservation_id, sh.title, st.show_date, st.start_time, st.end_time
            ORDER BY st.show_date DESC
        '''
        cursor.execute(query, (customer_id,))
        reservations = cursor.fetchall()

        return render_template('myreservations.html', reservations=reservations)
    except Exception as e:
        return f"Database Error: {e}"



@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']

        if not name or not email or not phone:
            flash("All fields are required!", "danger")
            return redirect(url_for('login'))

        # Save user data in session
        session['user'] = {
            'name': name,
            'email': email,
            'phone': phone
        }

        flash("Login successful!", "success")
        return redirect(url_for('home'))  # or whatever your homepage route is called

    return render_template('login.html')

@app.route('/logout')
def logout():
    # Clear the session to log out the user
    session.clear()
    flash("You’ve been logged out successfully!", "info")
    return redirect(url_for('login'))








if __name__ == '__main__':
    app.run(debug=True)
