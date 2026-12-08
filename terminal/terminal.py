#region Modules
import RPi.GPIO as GPIO
import time
import threading
import queue
from queue import Empty
import requests
from unidecode import unidecode
from request_auth import signed_json_request

GPIO.setmode(GPIO.BCM)
#enregion

#region CONFIG -----------------------------------------------------------------

class Config():
	def __init__(self, lang):

		# Basic configuration
		self.server_ip = "http://localhost:5000"
		self.inactivity_timeout = 5
		self.buzzer_mute = False

		# Messages in polish language, possibility of changing the language
		self.lang_pl = {
			"welcome_1":				"--System Drzwi--",
			"welcome_2":				" KARTA  //  KOD ",

			"code_controls":			"* OK    # ANULUJ",
			"code_loading":				"Czekaj...",
			"code_wrong_1":				"Zakaz wstepu!",
			"code_wrong_2":				"Niepopr. kod!",

			"code_no_user_1":			"Zakaz wstepu!",
			"code_no_user_2":			"Użyt. nie istn.!",

			"card_loading":				"Czekaj...",
			"card_wrong_1":				"Zakaz wstepu!",
			"card_wrong_2":				"Niepopr. karta!",

			"outside_hours_1":			"Zakaz wstepu!",
			"outside_hours_2":			"Poza godzinami!",

			"user_limit_1":				"Zakaz wstepu!",
			"user_limit_2":				"Przeludnienie!",

			"not_in_room_1":			"Zakaz wstepu!",
			"not_in_room_2":			"Nie jest w sali!",

			"unknown_error_1":			"Zakaz wstepu!",
			"unknown_error_2":			"Nieznany blad!",

			"card_bind_1":				"Przyloz karte,",
			"card_bind_2":				"aby przypisac...",

			"auth_ok_1":				"Witaj, {name}!",
			"auth_ok_2":				"Drzwi otwarte.",

			"bind_fail_generic_1":		"Rej. nieudana!",
			"bind_fail_generic_2":		"Sprob. ponownie!",

			"bind_fail_inuse_1":		"Rej. nieudana!",
			"bind_fail_inuse_2":		"Karta w uzyciu!",

			"bind_no_user_1":			"Rej. nieudana!",
			"bind_no_user_2":			"Użyt. nie istn.!",
		}
		self.lang_en = {
			"welcome_1":				"-- Door System--",
			"welcome_2":				" CARD  //  CODE ",

			"code_controls":			"* OK    # CANCEL",
			"code_loading":				"Please wait...",
			"code_wrong_1":				"Access denied!",
			"code_wrong_2":				"Invalid code!",

			"code_no_user_1":			"Access denied!",
			"code_no_user_2":			"No such user!",

			"card_loading":				"Please wait...",
			"card_wrong_1":				"Access denied!",
			"card_wrong_2":				"Invalid card!",

			"outside_hours_1":			"Access denied!",
			"outside_hours_2":			"Outside hours!",

			"user_limit_1":				"Access denied!",
			"user_limit_2":				"User limit!",

			"not_in_room_1":			"Access denied!",
			"not_in_room_2":			"Not in room!",

			"unknown_error_1":			"Access denied!",
			"unknown_error_2":			"Unknown error!",

			"card_bind_1":				"Tap card",
			"card_bind_2":				"to bind user...",

			"auth_ok_1":				"Hi, {name}!",
			"auth_ok_2":				"Door opened.",

			"bind_fail_generic_1":		"Reg. failed!",
			"bind_fail_generic_2":		"Try again!",

			"bind_fail_inuse_1":		"Reg. failed!",
			"bind_fail_inuse_2":		"Card in use!",

			"bind_no_user_1":			"Reg. failed!",
			"bind_no_user_2":			"No such user!",
		}

		# Setting user language
		if lang == "pl":
			self.lang = self.lang_pl
		if lang == "en":
			self.lang = self.lang_en
		else:
			self.lang = self.lang_en

#endregion ---------------------------------------------------------------------

#region Shared variables --------------------------------------------------

# Bus locks
i2c_lock = threading.Lock()
spi_lock = threading.Lock()

# Message queues for threads
LCD_queue_entry = queue.Queue()
LCD_queue_exit = queue.Queue()
door_queue = queue.Queue()

# Configuration object
config = Config("en")

# Session data
session = requests.Session() # Session object, cookies etc.
state = {
	"bind_user": None # User's Id for card assignment
}

#endregion ---------------------------------------------------------------------

#region Card authorization -------------------------------------------------

from mfrc522 import *

# Card reading thread
def card_thread(bus_id, device_id, reset_pin, lcd_queue, callback):

	# Creating card reader object
	# Warning: we are avoiding default function __init__, because it's too basic
	# and disallows the use of multiple card readers 
	spi_lock.acquire()
	reader = SimpleMFRC522.__new__(SimpleMFRC522)
	reader.READER = MFRC522(bus=bus_id, device=device_id, pin_rst=reset_pin)
	spi_lock.release()

	id_prev = None

	# Main loop
	while True:
		spi_lock.acquire()
		id = reader.read_id_no_block()

		if id != id_prev:
			if id is not None:
				# Code read, call function with arguments
				callback(id, lcd_queue)
			id_prev = id

		spi_lock.release()
		time.sleep(0.5)

# Function sending query to unlock the door
def card_unlock(id, lcd_queue, type):

	# Show loading message
	lcd_queue.put((config.lang["card_loading"], ""))

	# Send query
	response = signed_json_request(
		session, config.server_ip, "/card", {"card_id": str(id), "type": type}
	)
	print("Response:", response.status_code, response.text)

	# Interpret response
	if response.status_code == 200: # Success
		lcd_queue.put((config.lang["auth_ok_1"].format(name=unidecode(response.text)), config.lang["auth_ok_2"].format(name=unidecode(response.text))))
		door_queue.put(None)
	else:
		if response.status_code == 423: # Outside of access hours
			lcd_queue.put((config.lang["outside_hours_1"], config.lang["outside_hours_2"]))
		elif response.status_code == 421: # Too many users in a room
			lcd_queue.put((config.lang["user_limit_1"], config.lang["user_limit_2"]))
		elif response.status_code == 422: # Tries to leave without entering
			lcd_queue.put((config.lang["not_in_room_1"], config.lang["not_in_room_2"]))
		elif response.status_code == 420: # Incorrect card
			lcd_queue.put((config.lang["card_wrong_1"], config.lang["card_wrong_2"]))
		else: # Unknown error
			lcd_queue.put((config.lang["unknown_error_1"], config.lang["unknown_error_2"]))

# Function querying for card assignment
def card_bind(id, lcd_queue):

	# Show loading message
	lcd_queue.put((config.lang["card_loading"], ""))

	# Send query
	response = signed_json_request(
		session, config.server_ip, "/card_bind", {"card_id": str(id)}
	)
	print("Response:", response.status_code, response.text)

	# Interpret response
	if response.status_code == 200: # Success
		lcd_queue.put((config.lang["auth_ok_1"].format(name=unidecode(response.text)), config.lang["auth_ok_2"].format(name=unidecode(response.text))))
	elif response.status_code == 431: # Already in use by different user
		lcd_queue.put((config.lang["bind_fail_inuse_1"], config.lang["bind_fail_inuse_2"]))
	elif response.status_code == 432: # No user sent
		lcd_queue.put((config.lang["bind_no_user_1"], config.lang["bind_no_user_2"]))
	elif response.status_code == 433: # No such user
		lcd_queue.put((config.lang["bind_no_user_1"], config.lang["bind_no_user_2"]))
	else: # Unknown error
		lcd_queue.put((config.lang["bind_fail_generic_1"], config.lang["bind_fail_generic_2"]))

# Function called by card reading thread during entry
def card_entry(id, lcd_queue):
	print("Entry card:", id)

	# Try to bind card (if in bind mode)
	# or unlocking door
	if state["bind_user"] != None:
		card_bind(id, lcd_queue)
		state["bind_user"] = None
	else:
		card_unlock(id, lcd_queue, "entry")

# Function called by card reading thread during exit
def card_exit(id, lcd_queue):
	print("Exit card:", id)

	# Try to unlock door
	card_unlock(id, lcd_queue, "exit")

#endregion ---------------------------------------------------------------------

#region Managing displays ----------------------------------

from LCD import LCD # https://github.com/sterlingbeason/LCD-1602-I2C/blob/master/LCD.py

# Thread displaying message
def LCD_thread(i2c_addr, queue):

	# Creating LCD object
	i2c_lock.acquire()
	lcd = LCD(2, i2c_addr, True)
	i2c_lock.release()

	# Initial message
	queue.put((config.lang["welcome_1"], config.lang["welcome_2"]))

	while True:
		try:
			# Wait for messages queue
			(top, bottom) = queue.get(block=True, timeout=config.inactivity_timeout)

			# Update top row
			if top != None:
				i2c_lock.acquire()
				lcd.message(top.ljust(16, " "), 1)
				i2c_lock.release()

			# Update bottom row
			if bottom != None:
				i2c_lock.acquire()
				lcd.message(bottom.ljust(16, " "), 2)
				i2c_lock.release()

		except Empty:
			# During inactivity period, return to initial message
			i2c_lock.acquire()
			lcd.message(config.lang["welcome_1"].ljust(16, " "), 1)
			lcd.message(config.lang["welcome_2"].ljust(16, " "), 2)
			i2c_lock.release()

import board
import busio
from PIL import Image, ImageDraw, ImageFont
import adafruit_ssd1306

# Function for displaying messages on OLED
def OLED_display_text(oled, oled_top, oled_bottom):
	image = Image.new("1", (oled.width, oled.height))
	draw = ImageDraw.Draw(image)

	font = ImageFont.load_default()

	draw.text((10, 18), oled_top, font=font, fill=255)
	draw.text((10, 34), oled_bottom, font=font, fill=255)

	oled.image(image)
	oled.show()

# Thread for message display on OLED
def OLED_thread(i2c_addr, queue):

	# Creating OLED object 
	i2c_lock.acquire()

	i2c = busio.I2C(board.SCL, board.SDA)
	oled = adafruit_ssd1306.SSD1306_I2C(128, 64, i2c, addr=i2c_addr)
	oled_top = None
	oled_bottom = None

	oled.fill(0)
	oled.show()

	i2c_lock.release()

	# Initial message
	queue.put((config.lang["welcome_1"], config.lang["welcome_2"]))

	try:
		while True:
			try:
				# Awaiting messages
				(top, bottom) = queue.get(block=True, timeout=config.inactivity_timeout)

				# Update top row
				if top != None:
					oled_top = top

				# Update bottom row
				if bottom != None:
					oled_bottom = bottom

				# Update message on display
				i2c_lock.acquire()
				OLED_display_text(oled, oled_top, oled_bottom)
				i2c_lock.release()

			except Empty:
				# During inactivity period, return to initial message
				i2c_lock.acquire()
				OLED_display_text(oled, config.lang["welcome_1"], config.lang["welcome_2"])
				i2c_lock.release()
	finally:
		# Cleaining
		oled.fill(0)
		oled.show()

#endregion ---------------------------------------------------------------------

#region Code authorization -------------------------------------------------

from smbus import SMBus

# Thread reading keyboard
def keyboard_thread(bus_id, i2c_addr, lcd_queue, update_callback, cancel_callback, submit_callback):

	# Bus object
	bus = SMBus(bus_id)

	# Keys data
	ROW_COUNT = 4
	COL_COUNT = 3
	KEY_MAP = ["#", "0", "*", "9", "8", "7", "6", "5", "4", "3", "2", "1"]

	# Buffer for written datas
	buffer = ""

	prev_number = None

	try:
		while True:

			try:
				i2c_lock.acquire()
				number = None

				# Look for pressed key
				for col in range(COL_COUNT):
					col_scan = 0xFF & ~(1 << col) # Send only ones, with zero on check column
					pin_vals = bus.read_byte_data(i2c_addr, col_scan) # Read current data

					# Find row with zero value, it has pressed key
					for row in range(ROW_COUNT):
						if not (pin_vals & ((1 << row) << COL_COUNT)):
							number = row * COL_COUNT + col

				# Found key
				if number != prev_number:
					if number is not None:
						key = KEY_MAP[number]

						# Cancel - clear input
						if key == "#":
							buffer = ""
							cancel_callback(buffer, lcd_queue)

						# OK - confirming input
						elif key == "*":
							submit_callback(buffer, lcd_queue)
							buffer = ""

						# Update input
						else:
							buffer += key
							update_callback(buffer, lcd_queue)

					prev_number = number

			# Error handling
			except OSError as e:
				print("Keyboard thread error - ", e)
			finally:
				# Cleaning
				i2c_lock.release()

			# Delay between probing
			time.sleep(0.02)

	finally:
		# Cleaning
		i2c_lock.release()

# Function for sending query with code
def code_unlock(code, lcd_queue, type):

	# Display loading message
	lcd_queue.put((config.lang["code_loading"], None))

	# Send query
	response = signed_json_request(
		session, config.server_ip, "/code", {"code": code, "type": type}
	)
	print("Response:", response.status_code, response.text)

	# Interpret response
	if response.status_code == 200: # Sukces

		# Receiving and saving Cookie
		print("Cookies:", session.cookies.get_dict())
		state["bind_user"] = session.cookies.get_dict().get("bind_user", None)

		# Starting binding card or unlocking process
		# depending on state from cookie
		if state["bind_user"] != None:
			lcd_queue.put((config.lang["card_bind_1"], config.lang["card_bind_2"]))
		else:
			# Success message with added user name and deleted diacretic signs
			lcd_queue.put((config.lang["auth_ok_1"].format(name=unidecode(response.text)), config.lang["auth_ok_2"].format(name=unidecode(response.text))))
			door_queue.put(None)
	else:
		if response.status_code == 424: # Wrong card
			lcd_queue.put((config.lang["code_wrong_1"], config.lang["code_wrong_2"]))
		elif response.status_code == 433: # No such user
			lcd_queue.put((config.lang["code_no_user_1"], config.lang["code_no_user_2"]))
		elif response.status_code == 421: # Too many users in a room
			lcd_queue.put((config.lang["user_limit_1"], config.lang["user_limit_2"]))
		elif response.status_code == 423: # Outside of access hours
			lcd_queue.put((config.lang["outside_hours_1"], config.lang["outside_hours_2"]))
		elif response.status_code == 422: # tries to leave without entering first
			lcd_queue.put((config.lang["not_in_room_1"], config.lang["not_in_room_2"]))
		else: # Unknown error
			lcd_queue.put((config.lang["unknown_error_1"], config.lang["unknown_error_2"]))

# Function called during updating the code at entry
def code_entry_update(code, lcd_queue):
	lcd_queue.put((config.lang["code_controls"], "> " + "*" * len(code)))
	print("Entry code:", code)

# Function called during code submission at entry
def code_entry_submit(code, lcd_queue):
	print("Entry code submit:", code)
	code_unlock(code, lcd_queue, "entry")

# Function called during code cancel at entry
def code_entry_cancel(code, lcd_queue):
	code_entry_update(code, lcd_queue)
	print("Entry code cancel")

# Function called during updating the code at exit
def code_exit_update(code, lcd_queue):
	lcd_queue.put((config.lang["code_controls"], "> " + "*" * len(code)))
	print("Exit code:", code)

# Function called during code submission at exit
def code_exit_submit(code, lcd_queue):
	print("Exit code submit:", code)
	code_unlock(code, lcd_queue, "exit")

# FFunction called during code cancel at exit
def code_exit_cancel(code, lcd_queue):
	code_exit_update(code, lcd_queue)
	print("Exit code cancel")

#endregion ---------------------------------------------------------------------

#region Managing door and buzzer -------------------------------------

# Thread for managing doors and buzzer
def door_thread():

	# initialization setup
	buzzer_pin = 19
	GPIO.setup(buzzer_pin, GPIO.OUT)
	buzzer_pwm = GPIO.PWM(buzzer_pin, 500)

	door_pin = 21
	GPIO.setup(door_pin, GPIO.OUT)

	try:
		# success initialization buzzing
		buzz(buzzer_pwm, 0.1)

		while True:

			# Await message
			door_queue.get()

			# Open door and buzz
			print("Door Opened!")
			GPIO.output(door_pin, GPIO.HIGH)
			buzz(buzzer_pwm, 3)
			GPIO.output(door_pin, GPIO.LOW)
			print("Door Closed!")

			# Clear queue in case of constant
			# opening and closing with too many messages
			with door_queue.mutex:
				door_queue.queue.clear()

	finally:
		# Cleaning
		buzzer_pwm.stop()
		GPIO.output(door_pin, GPIO.LOW)

# Buzzing function
def buzz(buzzer_pwm, t=0.5):

	# Skip execution in silent mode
	if config.buzzer_mute:
		time.sleep(t)
		return

	# Play sound with PWM
	buzzer_pwm.start(0)

	for dc in range(0, 101, 5):
		buzzer_pwm.ChangeDutyCycle(dc)
		time.sleep(t/20)

	buzzer_pwm.stop()

#endregion ---------------------------------------------------------------------

#region Initialization ----------------------------------------------------------

try:

	# Entry reader thread
	thread_reader_entry = threading.Thread(target=card_thread, group=None, args=[0, 0, 23, LCD_queue_entry, card_entry])
	thread_reader_entry.start()

	# Exit reader thread
	thread_reader_exit = threading.Thread(target=card_thread, group=None, args=[0, 1, 24, LCD_queue_exit, card_exit])
	thread_reader_exit.start()

	# Entry display thread
	thread_lcd_entry = threading.Thread(target=LCD_thread, group=None, args=[0x27, LCD_queue_entry])
	thread_lcd_entry.start()

	# Exit display thread
	thread_oled_exit = threading.Thread(target=OLED_thread, group=None, args=[0x3c, LCD_queue_exit])
	thread_oled_exit.start()

	# Door thread
	thread_door = threading.Thread(target=door_thread, group=None)
	thread_door.start()

	# Entry keyboard thread
	thread_keyboard_entry = threading.Thread(target=keyboard_thread, group=None, args=[1, 0x20, LCD_queue_entry, code_entry_update, code_entry_cancel, code_entry_submit])
	thread_keyboard_entry.start()

	# Exit keyboard thread
	thread_keyboard_exit = threading.Thread(target=keyboard_thread, group=None, args=[1, 0x24, LCD_queue_exit, code_exit_update, code_exit_cancel, code_exit_submit])
	thread_keyboard_exit.start()

	# Ready message
	print("Ready!")

	# Await the end of all thread
	thread_reader_entry.join()
	thread_reader_exit.join()
	thread_lcd_entry.join()
	thread_oled_exit.join()
	thread_door.join()
	thread_keyboard_entry.join()
	thread_keyboard_exit.join()

finally:
	# Cleaning
	GPIO.cleanup()
	exit(0)
