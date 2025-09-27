from flask import Flask,request,render_template,redirect,url_for,session,flash,jsonify, Response
from otp import genotp
import bcrypt
import os
import re
from cmail import send_mail
from stoken import endata,dedata
from itsdangerous import SignatureExpired
from mysql.connector import (connection)
mydb = connection.MySQLConnection(user='root',host='localhost',password='@Itsmeinnocent00',db='ecommee')
import razorpay
client = razorpay.Client(auth=("rzp_test_RL09zWiX8Ro8fO", "dbg0Wc4x3V7PZgfGtlp5gFV6"))
import pdfkit
config=pdfkit.configuration(wkhtmltopdf=r'C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe')
app = Flask(__name__)
app.secret_key = b'vA\x9b\xe4U' #it comes from import os | os.urandom(5)
@app.route('/')
def home():
    return render_template('welcome.html')

@app.route('/index')
def index():
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items')
        all_itemsdata=cursor.fetchall()
        print(all_itemsdata)
    except Exception as e:
        print(f'Error is {e}')
        flash('could fetch ietms data')
        return redirect(url_for('index'))
    else:
        return render_template('index.html',all_itemsdata=all_itemsdata)

@app.route('/admincreate',methods=['GET',"POST"])
def admincreate():
    if request.method=='POST':
        print(request.form)
        adminname=request.form['username']
        adminemail=request.form['email']
        adminpassword=request.form['password']
        adminaddress=request.form['address']
        adminagree=request.form['agree']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(email) from admindata where email=%s',[adminemail])
            count_email=cursor.fetchone()
        except Exception as e:
            print(e)
            flash('Database connection lost')
            return redirect(url_for('admincreate'))
        else:
            if count_email[0]==0:
                gotp=genotp()
                admindata={'adminname':adminname,'adminemail':adminemail,'adminpassword':adminpassword,'adminaddress':adminaddress,'adminagree':adminagree,'adminotp':gotp}
                subject='Use otp for Ecom App verification'
                body=f'otp for Admin registration : {gotp}'
                send_mail(to=adminemail,subject=subject,body=body)
                flash(f'OTP has been sent to given email{adminemail}')
                return redirect(url_for('adminotpverify',enadmin=endata(data=admindata)))
            elif count_email[0]==1:
                flash('Email already existed')
                return redirect(url_for('adminlogin'))   
    return render_template('admincreate.html')

@app.route('/adminotpverify/<enadmin>',methods=['GET','POST'])
def adminotpverify(enadmin):
    try:
        deadmin = dedata(enadmin)
    except SignatureExpired as e:
        print(f'Token has expired. Reason: {e}')
        flash('otp has expired')
        return redirect(url_for('admincreate'))
    except Exception as e:
        print(e)
        flash('could not verify otp')
        return redirect(url_for('admincreate'))
    else:
        if request.method == 'POST':
            given_otp = request.form['otp']
            # print(deadmin)
            if given_otp == deadmin['adminotp']:
                try:
                    hash_pwd = bcrypt.hashpw(deadmin['adminpassword'].encode('utf-8'),bcrypt.gensalt())
                    cursor = mydb.cursor(buffered = True)
                    cursor.execute('insert into admindata(username,email,password,agreed,address) values(%s,%s,%s,%s,%s)',[deadmin['adminname'],deadmin['adminemail'],hash_pwd,deadmin['adminagreed'],deadmin['adminaddress']])
                    mydb.commit()
                    cursor.close()
                except Exception as e:
                    print(e)
                    flash('could not store your details')
                    return redirect(url_for('admincreate'))
                else:
                    flash("details stored successfully")
                    return redirect(url_for('adminlogin'))
            else:
                flash('otp is wrong')
                #return redirect('wrong otp')
    return render_template('adminotp.html')

@app.route('/adminlogin',methods=['GET','POST'])
def adminlogin():
    if request.method=='POST':
        login_email=request.form['email']
        login_password=request.form['password'].encode('utf-8')
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(email) from admindata where email=%s',[login_email])
            count_email=cursor.fetchone()  #(1,) or (0,))
        except Exception as e:
            print(e)
            flash('Database connection lost while login')
            return redirect(url_for('adminlogin'))
        else:
            if count_email[0]==1:
                cursor.execute('select password from admindata where email=%s',[login_email])
                stored_password=cursor.fetchone()
                if bcrypt.checkpw(login_password,stored_password[0]):
                    session ['admin']=login_email
                    return redirect(url_for('adminpanel'))
                else:
                    flash('password was wrong')
                    return redirect(url_for('adminlogin'))
            elif count_email[0]==0:
                flash('Email not found')
                return redirect(url_for('adminlogin'))
    return render_template('adminlogin.html')
@app.route('/adminpanel')
def adminpanel():
    if session.get('admin'):
        return render_template('adminpanel.html')
    else:
        flash('pls login to access dashboard')
        return redirect(url_for('adminlogin'))

@app.route('/additem',methods=['GET','POST'])
def additem():
    if session.get('admin'):
        if request.method=='POST':
            item_name=request.form['title']
            item_description=request.form['Description']
            item_price=request.form['price']
            item_quantity=request.form['quantity']
            item_category=request.form['category']
            item_imagedata=request.files['file']
            print(request.form)
            print(item_imagedata.filename)
            imagename=item_imagedata.filename
            print(imagename.split('.'))
            img_name=genotp()+'.'+imagename.split('.')[-1]
            print(img_name)
            filepath=os.path.abspath(__file__)
            print(filepath)
            dpath=os.path.dirname(filepath)
            print(dpath)
            static_path=os.path.join(dpath,'static')
            print(static_path)
            item_imagedata.save(os.path.join(static_path,img_name))
            try:
                cursor = mydb.cursor(buffered=True)
                cursor.execute('select adminid from admindata where email=%s',[session.get('admin')])
                admin_id = cursor.fetchone()
                if admin_id:
                    cursor.execute('insert into items(itemid,item_name,item_description,price,quantity,category,item_image,added_by)  values(uuid_to_bin(uuid()),%s,%s,%s,%s,%s,%s,%s)',[item_name,item_description,item_price,item_quantity,item_category,img_name,admin_id[0]])
                    mydb.commit()
                    cursor.close()
                else:
                    flash('admin details not found')
                    return redirect(url_for('additem'))
            except Exception as e:
                print(f'Error is {e}')
                flash('could not store item details')
                return redirect(url_for('additem'))
            else:
                flash('item details added successfully')
                return redirect(url_for('additem'))
        return render_template('additem.html')
    else:
        flash('to add item pls login')
        return redirect(url_for('adminlogin'))
@app.route('/view_allitems')
def view_allitems():
    if session.get('admin'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select adminid from admindata where email=%s',[session.get('admin')])
            admin_id=cursor.fetchone()
            if admin_id:
                cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where added_by=%s',[admin_id[0]])
                all_itemsdata=cursor.fetchall()
                print(all_itemsdata)
            else:
                flash('admin details not found')
                return redirect(url_for('additem'))
        except Exception as e:
            print(f'Error is {e}')
            flash('could not fetch items data')
            return redirect(url_for('adminpanel'))
        else:
            return render_template('viewall_items.html',all_itemsdata=all_itemsdata)
    else:
        flash(f'please login to view all items')
        return redirect(url_for('adminlogin'))
@app.route('/view_item/<itemid>')
def view_item(itemid):
    if session.get('admin'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select adminid from admindata where email=%s',[session.get('admin')])
            admin_id=cursor.fetchone()
            if admin_id:
                cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where itemid=uuid_to_bin(%s) and added_by=%s',[itemid,admin_id[0]])
                item_data=cursor.fetchone()
                print(item_data)
            else:
                flash('admindetails not found')
                return redirect(url_for('adminpanel'))
        except Exception as e:
            print(f'Error is {e}')
            flash('could fetch items data')
            return redirect(url_for('adminpanel'))
        else:
            return render_template('view_item.html',item_data=item_data)
    else:
        flash('To view all item pls login')
        return redirect(url_for('adminlogin'))
@app.route('/delete_item/<itemid>')
def delete_item(itemid):
    if session.get('admin'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select adminid from admindata where email=%s',[session.get('admin')])
            admin_id=cursor.fetchone()
            if admin_id:
                cursor.execute('select item_image from items where itemid=uuid_to_bin(%s) and added_by=%s',[itemid,admin_id[0]])
                stored_imagename=cursor.fetchone()
                if stored_imagename:
                    filepath=os.path.abspath(__file__)
                    print(filepath)
                    dpath=os.path.dirname(filepath)
                    print(dpath)
                    static_path=os.path.join(dpath,'static')
                    print(static_path)   
                    #os.remove(os.path.join(static_path,stored_imagename[0])) 
                    cursor.execute('delete from items where itemid=uuid_to_bin(%s) and added_by=%s',[itemid,admin_id[0]])
                    mydb.commit()
                    cursor.close()
                else:
                   flash('Could not find image')
                   return redirect(url_for('view_allitems'))
            else:
                flash('Could not find admin details')
                return redirect(url_for('adminpanel'))
        except Exception as e:
            print(e)
            flash('Could not delete image')
            return redirect(url_for('view_allitems'))
        else:
            flash('Item deleted successfully')
            return redirect(url_for('view_allitems'))
    else:
        flash('To delete pls login')
        return redirect(url_for('adminlogin'))
@app.route('/updateitem/<itemid>',methods=['GET','POST'])
def updateitem(itemid):
    if session.get('admin'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select adminid from admindata where email=%s',[session.get('admin')])
            admin_id=cursor.fetchone()
            if admin_id:
                cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where itemid=uuid_to_bin(%s) and added_by=%s',[itemid,admin_id[0]])
                item_data=cursor.fetchone()
                print(item_data)
            else:
                flash('admindetails not found')
                return redirect(url_for('adminpanel'))
        except Exception as e:
            print(f'Error is {e}')
            flash('could fetch items data')
            return redirect(url_for('adminpanel'))
        if request.method=='POST':
            try:
                updated_itemname=request.form['title']
                updated_itemdesc=request.form['Description']
                updated_itemquantity=request.form['quantity']
                updated_itemprice=request.form['price']
                updated_itemcategory=request.form['category']
                updated_itemimage=request.files['file']
                print(request.form)
                print(updated_itemimage)
                if updated_itemimage.filename=='':
                    img_name=item_data[6]
                else:
                    img_name=genotp()+'.'+updated_itemimage.filename.split('.')[-1]
                    filepath=os.path.abspath(__file__)
                    print(filepath)
                    dpath=os.path.dirname(filepath)
                    print(dpath)
                    static_path=os.path.join(dpath,'static')
                    print(static_path)
                    os.remove(os.path.join(static_path,item_data[6])) 
                    updated_itemimage.save(os.path.join(static_path,img_name))
                cursor.execute('update items set item_name=%s,item_description=%s,price=%s,quantity=%s,category=%s,item_image=%s where itemid=uuid_to_bin(%s) and added_by=%s',[updated_itemname,updated_itemdesc,updated_itemprice,updated_itemquantity,updated_itemcategory,img_name,itemid,admin_id[0]])
                mydb.commit()
                cursor.close()
            except Exception as e:
                print(e)
                flash('couldnot update item details')
                return redirect(url_for('updateitem',itemid=itemid))
            else:
                flash('item updated succesfully')
                return redirect(url_for('view_item',itemid=itemid))
        return render_template('update_item.html',item_data=item_data)
    else:
        flash('To update an item pls login')
        return redirect(url_for('adminlogin'))
@app.route('/adminprofileupdate',methods=['GET','POST'])
def adminprofileupdate():
    if session.get('admin'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select * from admindata where email=%s',[session.get('admin')])
            stored_data=cursor.fetchone()
        except Exception as e:
            print(e)
            flash('could not fetch admin deatils')
            return redirect(url_for('adminpanel'))
        else:
            if request.method=='POST':
                try:
                    updated_username=request.form['adminname']
                    updated_address=request.form['address']
                    updated_phone=request.form['phone']
                    updated_profilepic=request.files['file']
                    print(updated_profilepic)
                    if updated_profilepic.filename=='':
                        display_img=stored_data[7]
                    else:
                        display_img=genotp()+'.'+updated_profilepic.filename.split('.')[-1]       
                        filepath=os.path.abspath(__file__)
                        print(filepath)
                        dpath=os.path.dirname(filepath)
                        print(dpath)
                        static_path=os.path.join(dpath,'static')
                        print(static_path)
                        if stored_data[7]:
                            os.remove(os.path.join(static_path,stored_data[7]))
                        updated_profilepic.save(os.path.join(static_path,display_img))
                except Exception as e:
                    print(e)
                    flash('couldnot update admin details')
                    return redirect(url_for('adminpanel'))
                else:
                    cursor.execute('update admindata set username=%s,phone_no=%s,address=%s,profile_img=%s where email=%s',[updated_username,updated_phone,updated_address,display_img,session.get('admin')])
                    mydb.commit()
                    cursor.close()
                    flash('fprofile update successfully')
                    return redirect(url_for('adminprofileupdate'))
            return render_template('adminupdate.html',stored_data=stored_data)
    else:
        flash('To update admin pls login')
        return redirect(url_for('adminlogin'))  
@app.route('/adminlogout')
def adminlogout():
    if session.get('admin'):
        session.pop('admin')
        return redirect(url_for('adminlogin'))
    else:
        flash('to logout pls login')
        return redirect(url_for('adminlogin'))
@app.route('/usercreate',methods=['GET',"POST"])
def usercreate():
    if request.method=='POST':
        print(request.form)
        username=request.form['name']
        useremail=request.form['email']
        userpassword=request.form['password']
        useraddress=request.form['address']
        userphoneno=request.form['phone_no']
        usergender=request.form['usergender']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(username) from userdata where useremail=%s',[useremail])
            count_email=cursor.fetchone()
        except Exception as e:
            print(e)
            flash('Database connection lost')
            return redirect(url_for('usercreate'))
        else:
            if count_email[0]==0:
                gotp=genotp()
                userdata={'username':username,'useremail':useremail,'userpassword':userpassword,'useraddress':useraddress,'userphoneno':userphoneno,'usergender':usergender,'userotp':gotp}
                subject='Use otp for Ecom App verification'
                body=f'otp for User registration : {gotp}'
                send_mail(to=useremail,subject=subject,body=body)
                flash(f'OTP has been sent to given email{useremail}')
                return redirect(url_for('userotpverify',en_user=endata(data=userdata)))
            elif count_email[0]==1:
                flash('Email already existed')
                return redirect(url_for('userlogin'))   
    return render_template('usersignup.html')

@app.route('/userotpverify/<en_user>',methods=['GET','POST'])
def userotpverify(en_user):
    try:
        deuser = dedata(en_user)
    except SignatureExpired as e:
        print(f'Token has expired. Reason: {e}')
        flash('otp has expired')
        return redirect(url_for('usercreate'))
    except Exception as e:
        print(e)
        flash('could not verify otp')
        return redirect(url_for('usercreate'))
    else:
        if request.method == 'POST':
            given_otp = request.form['otp']
            # print(deadmin)
            if given_otp == deuser['userotp']:
                try:
                    hash_pwd = bcrypt.hashpw(deuser['userpassword'].encode('utf-8'),bcrypt.gensalt())
                    cursor = mydb.cursor(buffered = True)
                    cursor.execute('insert into userdata(username,useremail,password,phone_no,address,usergender) values(%s,%s,%s,%s,%s,%s)',[deuser['username'],deuser['useremail'],hash_pwd,deuser['userphoneno'],deuser['useraddress'],deuser['usergender']])
                    mydb.commit()
                    cursor.close()
                except Exception as e:
                    print(e)
                    flash('could not store your details')
                    return redirect(url_for('usercreate'))
                else:
                    flash("details stored successfully")
                    return redirect(url_for('userlogin'))
            else:
                flash('otp is wrong')
                #return redirect('wrong otp')
    return render_template('userotp.html')

@app.route('/userlogin',methods=['GET','POST'])
def userlogin():
    if request.method=='POST':
        login_email=request.form['email']
        login_password=request.form['password'].encode('utf-8')
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(useremail) from userdata where useremail=%s',[login_email])
            count_email=cursor.fetchone()  #(1,) or (0,))
        except Exception as e:
            print(e)
            flash('Database connection lost while login')
            return redirect(url_for('userlogin'))
        else:
            if count_email[0]==1:
                cursor.execute('select password from userdata where useremail=%s',[login_email])
                stored_password=cursor.fetchone()
                if bcrypt.checkpw(login_password,stored_password[0]):
                    session ['user']=login_email
                    if not session.get(login_email):
                        session[login_email]={}
                    return redirect(url_for('index'))
                else:
                    flash('password was wrong')
                    return redirect(url_for('userlogin'))
            elif count_email[0]==0:
                flash('Email not found')
                return redirect(url_for('userlogin'))
    return render_template('userlogin.html')

#user logout
@app.route('/userlogout')
def userlogout():
    if session.get('user'):
        session.pop('user')
        return redirect(url_for('userlogin'))
    else:
        flash('To logout please login first')
        return redirect(url_for('userlogin'))
@app.route('/addcart/<itemid>')
def addcart(itemid):
    if session.get('user'):
        try:
            cursor = mydb.cursor(buffered=True)
            cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where itemid=uuid_to_bin(%s)',[itemid])
            itemdata = cursor.fetchone()
        except Exception as e:
            print(f'Error is {e}')
            flash('could not fetch item data')
            return redirect(url_for('index'))
        else:
            print(session)
            if itemid not in session[session.get('user')]:
                session[session.get('user')][itemid]=[itemdata[1],itemdata[3],1,itemdata[5],itemdata[6]]
                session.modified = True
                print(session)
                flash('item added to cart')
                return redirect(url_for('index'))
            else:
                session[session.get('user')][itemid][2]+=1
                session.modified=True
                print(session)
                flash('Item already in cart')
                return redirect(url_for('index'))
    else:
        flash('to add item into cart pls login')
        return redirect(url_for('userlogin'))   
@app.route('/viewcart')
def viewcart():
    if session.get('user'):
        items=session[session.get('user')]
        if items:
            return render_template('cart.html',items=items)
        else:
            flash('no item added to cart')
            return render_template('cart.html',items=items)
    else:
        flash(f'pls login to view cart items')
        return redirect(url_for('adminlogin'))

#remove cart items
@app.route('/removecartitem/<itemid>')
def removecartitem(itemid):
    if session.get('user'):
        if session[session.get('user')]:
            session[session.get('user')].pop(itemid)
            flash(f'{itemid} removed from cart')
            return redirect(url_for('viewcart'))
        else:
            flash('no items in cart to remove')
            return redirect(url_for('index'))
    else:
        flash('pls login to remove items from cart')
        return redirect(url_for('userlogin'))
    
#category
@app.route('/category/<ctype>')
def category(ctype):
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where category=%s',[ctype])
        items_data=cursor.fetchall()
    except Exception as e:
        print(f'Error is {e}')
        flash('could not fetch data')
        return redirect(url_for('index'))
    else:
        return render_template('dashboard.html',items_data=items_data)
    
#forgotpassword
@app.route('/forgotpassword',methods=['GET','POST'])
def forgotpassword():
    if request.method=='POST':
        user_givenemail=request.form['email']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(useremail) from userdata where useremail=%s',[user_givenemail])
            count_email=cursor.fetchone()
        except Exception as e:
            print(e)
            flash('Database connection lost')
            return redirect(url_for('usercreate'))
        else:
            if count_email[0]==1:
                subject='Reset link for user password'
                body=f"use the given link for update password : {url_for('newpassword',id_user=endata(user_givenemail),_external=True)}"
                send_mail(to=user_givenemail,body=body,subject=subject)
                flash(f'Reset link has been sent to given mail {user_givenemail}')
                return redirect(url_for('forgotpassword'))
            elif count_email[0]==0:
                flash('please create account by sign up')
                return redirect(url_for('usercreate'))
    return render_template('forgotpassword.html')
#new password
@app.route('/newpassword/<id_user>',methods=['GET','PUT'])
def newpassword(id_user):
    try:
        useremail=dedata(id_user)
    except Exception as e:
        print(e)
        flash('could not get the user email')
        return redirect(url_for('forgotpassword'))
    else:
        if request.method=='PUT':
            npassword=request.get_json()
            print(npassword['new_password'])
            cursor=mydb.cursor(buffered=True)
            hash_updatedpwd=bcrypt.hashpw(npassword['new_password'].encode('utf-8'),bcrypt.gensalt())
            print(hash_updatedpwd)
            cursor.execute('update userdata set password=%s where useremail=%s',[hash_updatedpwd,useremail])
            mydb.commit()
            cursor.close()
            flash('password updated successfully')
            return jsonify({"message":"password updated successfully"})
    return render_template('newpassword.html',id_user=id_user)
#payment
@app.route('/pay/<itemid>',methods=['GET','POST'])
def pay(itemid):
    if session.get('user'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where itemid=uuid_to_bin(%s)',[itemid])
            item_data=cursor.fetchone()
        except Exception as e:
            print(f'Error is {e}')
            flash('Could not fetch item data')
            return redirect(url_for('index'))
        else:
            if request.method=='POST':
                quantity=int(request.form['qyt'])
            price=item_data[3]*100
            amount=int(quantity * price)
            print(f'Creating payment for item : {itemid} with total_amount {amount} name {item_data[1]}')
            order=client.order.create({
                "amount":amount,
                "currency":"INR",
                "receipt":"receipt#1",
                "payment_capture":"1"
                })
            print(f"Order created :{order}")
            return render_template('pay.html',name=item_data[1],order=order,itemid=itemid,total_amount=amount,quantity=quantity)
    else:
        flash('please login first')
        return redirect(url_for('userlogin'))

@app.route('/success',methods=['POST'])
def success():
    if session.get('user'):
        payment_id=request.form['razorpay_payment_id']
        order_id=request.form['razorpay_order_id']
        signature=request.form['razorpay_signature']
        itemid=request.form['itemid']
        total_amount=request.form['total_price']
        quantity=request.form['qyt']
        item_name=request.form['name']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where itemid=uuid_to_bin(%s)',[itemid])
            item_data=cursor.fetchone()
        except Exception as e:
            print(f'Error is {e}')
            flash('Could not fetch data')
            return redirect(url_for('index'))
        else:
            params_dict={
                "razorpay_payment_id":payment_id,
                "razorpay_order_id":order_id,
                "razorpay_signature":signature
            }
            try:
                client.utility.verify_payment_signature(params_dict)
            except razorpay.errors.SignatureVerifcationError:
                return 'Payment verification failed!',400
            else:
                cursor.execute('select userid from userdata where useremail=%s',[session.get('user')])
                user_id=cursor.fetchone()
                cursor.execute('insert into orders(order_id,item_id,item_name,quantity,item_image,total_amount,payment_by) values(%s,uuid_to_bin(%s),%s,%s,%s,%s,%s)',[order_id,itemid,item_name,quantity,item_data[6],total_amount,user_id[0]])
                mydb.commit()
                flash('order details registered successfully')
                return redirect(url_for('index'))
    else:
        flash('Please login first')
        return redirect(url_for('userlogin'))
    
#my orders
@app.route('/myorders')
def myorders():
    if session.get('user'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select userid from userdata where useremail=%s',[session.get('user')])
            user_id=cursor.fetchone()
            cursor.execute('select bin_to_uuid(item_id),order_id,item_name,quantity,item_image,total_amount from orders where payment_by=%s',[user_id[0]])
            orderlist=cursor.fetchall()
        except Exception as e:
            print(e)
            flash('could not fetch order details')
            return redirect(url_for('index'))
        else:
            if orderlist:
                return render_template('orders.html',orderlist=orderlist)
            else:
                flash('no orders placed')
                return redirect(url_for('index'))
    else:
        flash('Please login first')
        return redirect(url_for('userlogin'))

#get invoice
@app.route('/getinvoice/<orderid>.pdf')
def getinvoice(orderid):
    if session.get('user'):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select userid,username,useremail,usergender,address,phone_no from userdata where useremail=%s',[session.get('user')])
            user_data=cursor.fetchone()
            cursor.execute('select bin_to_uuid(item_id),order_id,item_name,quantity,item_image,total_amount from orders where payment_by=%s',[user_data[0]])
            order_data=cursor.fetchone()
            try:
                html=render_template('bill.html',order_data=order_data,user_data=user_data)
                pdf=pdfkit.from_string(html,False,configuration=config)
                response=Response(pdf,content_type='application/pdf')
                response.headers['content-Dispositon']='inline; filename=output.pdf'
                return response
            except Exception as e:
                print(e)
                flash('could not convert pdf')
                return redirect(url_for('myorders'))
        except Exception as e:
            print(e)
            flash('could not fetch order details')
            return redirect(url_for('index'))
    else:
        flash('Please login first')
        return redirect(url_for('userlogin'))

#description
@app.route('/description/<itemid>')
def description(itemid):
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where itemid=uuid_to_bin(%s)',[itemid])
        desc_item=cursor.fetchone()
    except Exception as e:
        print(f'Error is {e}')
        flash('Could not fetch items data')
        return redirect(url_for('index'))
    else:
        return render_template('description.html',desc_item=desc_item)
    
# add reviews
@app.route('/addreview/<itemid>',methods=['GET','POST'])
def addreview(itemid):
    if session.get('user'):
        if request.method=='POST':
            review_title=request.form['title']
            review_text=request.form['review']
            review_rating=request.form['rate']
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('select userid from userdata where useremail=%s',[session.get('user')])
                user_id=cursor.fetchone()
                if user_id:
                    cursor.execute('insert into reviews(review_title,review_text,rating,itemid,userid) values(%s,%s,%s,uuid_to_bin(%s),%s)',[review_title,review_text,review_rating,itemid,user_id[0]])
                    mydb.commit()
                    cursor.close()
                else:
                    flash('Could not fetch user details')
                    return redirect(url_for('description',itemid=itemid))
            except Exception as e:
                print(e)
                flash('could not fetch user details')
                return redirect(url_for('description',itemid=itemid))
            else:
                flash('Review added succesfully')
                return redirect(url_for('description',itemid=itemid))
        return render_template('review.html')
    else:
        flash('Please login first')
        return redirect(url_for('userlogin'))

@app.route('/user_search',methods=['GET','POST'])
def user_search():
    if request.method=='POST':
        sdata=request.form['search']
        strg=['A-Za-z0-9']
        pattern=re.compile(f'^{strg}',re.IGNORECASE)
        if re.match(pattern,sdata):
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('select bin_to_uuid(itemid),item_name,item_description,price,quantity,category,item_image from items where item_name like %s or item_description like %s or price like %s or quantity like %s or category like %s or item_image like %s',['%'+sdata+'%','%'+sdata+'%','%'+sdata+'%','%'+sdata+'%','%'+sdata+'%','%'+sdata+'%'])
                search_result=cursor.fetchall()
            except Exception as e:
                print(e)
                flash('could fetch search result')
                return redirect(url_for('index'))
            else:
                return render_template('dashboard.html',items_data=search_result)
        else:
            flash('No search data given')
            return redirect(url_for('index'))  
app.run(debug=True,use_reloader=True)