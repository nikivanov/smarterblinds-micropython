from machine import Pin
import uasyncio as asyncio
import micropython
from microdot.microdot import Microdot, send_file
from schedule import loadSchedule, saveSchedule, Schedule
import ujson as json
import network
import time
import urequests
from machine import RTC
import ntptime
import sys

Pin("LED", Pin.OUT).on()

micropython.alloc_emergency_exception_buf(100)


app = Microdot()

UP_PIN_NUM = 0
up_pin = Pin(UP_PIN_NUM, Pin.OUT)
up_pin.value(True)
DOWN_PIN_NUM = 1
down_pin = Pin(DOWN_PIN_NUM, Pin.OUT)
down_pin.value(True)

device_lock = asyncio.Lock()
device_busy = False

def on_up_button(on: bool):
    up_pin.value(on)

def on_down_button(on: bool):
    down_pin.value(on)

async def move_to_preset():
    if device_lock.locked():
        print("Device is busy.")
        return
    
    await device_lock.acquire()

    try:
        print("Moving to preset position...")
        on_up_button(True)
        await asyncio.sleep(0.1)
        on_up_button(False)
        await asyncio.sleep(0.1)
        on_up_button(True)
        await asyncio.sleep(0.1)
        on_up_button(False)
        await asyncio.sleep(0.1)
    finally:
        device_lock.release()
    
    print("Blinds moving to preset position")
    

async def raise_blinds():
    if device_lock.locked():
        print("Device is busy.")
        return
    
    await device_lock.acquire()

    try:
        print("Raising blinds...")
        on_up_button(True)
        await asyncio.sleep(2)  
        on_up_button(False)
    finally:
        device_lock.release()
        print("Blinds raising")

async def lower_blinds():
    if device_lock.locked():
        print("Device is busy.")
        return
    
    await device_lock.acquire()

    try:
        print("Lowering blinds...")
        on_down_button(True)
        await asyncio.sleep(2)  
        on_down_button(False)
    finally:
        device_lock.release()
        print("Blinds lowering")

UPPER_TOUCH_PIN_NUM = 2
LOWER_TOUCH_PIN_NUM = 3

upper_touch_pin = Pin(UPPER_TOUCH_PIN_NUM, Pin.IN, Pin.PULL_DOWN)
down_touch_pin = Pin(LOWER_TOUCH_PIN_NUM, Pin.IN, Pin.PULL_DOWN)

upper_touch_pin.irq(trigger=Pin.IRQ_RISING, handler=lambda _:  on_up_button(True))
upper_touch_pin.irq(trigger=Pin.IRQ_FALLING, handler=lambda _: on_up_button(False))
down_touch_pin.irq(trigger=Pin.IRQ_RISING, handler=lambda _: on_down_button(True))
down_touch_pin.irq(trigger=Pin.IRQ_FALLING, handler=lambda _: on_down_button(False))


@app.route('/')
async def index(request):
    return send_file('www/index.html')

@app.route('/jquery-3.7.1.min.js')
async def jquery(request):
    return send_file('www/jquery-3.7.1.min.js')

@app.route('/index.html')
async def index_html(request):
    return send_file('www/index.html')

@app.get('/getSchedule')
async def get_schedule(request):
    return schedule.to_dict()

@app.post('/saveSchedule')
async def save_schedule(request):
    global schedule
    if request.json is None:
        print("Bad request: no JSON data")
        raise ValueError("No JSON data provided")
    
    data = request.json
    schedule = Schedule.from_dict(data)
    saveSchedule(schedule)

    await set_time_and_tasks(schedule)
    return {'status': 'success'}

@app.post('/raiseBlinds')
async def raise_blinds_route(request):
    asyncio.create_task(raise_blinds())
    return {'status': 'raising'}

@app.post('/lowerBlinds')
async def lower_blinds_route(request):
    asyncio.create_task(lower_blinds())
    return {'status': 'lowering'}

@app.post('/moveToPreset')
async def move_to_preset_route(request):
    asyncio.create_task(move_to_preset())
    return {'status': 'moving to preset'}


schedule_task: asyncio.Task | None = None
async def run_schedule(schedule: Schedule):
    print("Setting schedule...")
    async def coro(schedule: Schedule):
        """Run scheduled tasks based on the provided schedule"""
        day_arr  = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        while True:
            now = RTC().datetime()
            current_day = day_arr[now[3]]
            current_hour = now[4]
            current_minute = now[5]

            for item in schedule.items:
                if item.enabled:
                    if item.dayOfWeek.lower() == current_day and item.hour == current_hour and item.minute == current_minute:
                        print(f"Executing scheduled task for {item.dayOfWeek} at {item.hour}:{item.minute}")
                        await move_to_preset()
                        await asyncio.sleep(61)  # Prevent re-trigger within the same minute

            await asyncio.sleep(1)  # Check every 20 seconds

    global schedule_task
    if schedule_task is not None:
        print("Cancelling existing schedule task...")
        schedule_task.cancel()

    schedule_task = asyncio.create_task(coro(schedule))
    print("Schedule set.")


async def set_time_and_tasks(schedule: Schedule):
    try:
        print(f"Setting time using timezone: {schedule.timezone}")
        attempt = 0
        success = False
        while attempt < 10:
            try:
                ntptime.settime()
                success = True
                break
            except Exception as e:
                print(f"Error setting time via NTP: {e}")
                attempt += 1
                await asyncio.sleep(1)

        if not success:
            print("Failed to set time via NTP after multiple attempts.")
            return

        attempt = 0
        success = False
        while attempt < 10:
            try:
                url = f"http://worldtimeapi.org/api/timezone/{schedule.timezone}"
                response = urequests.get(url)
                data = response.json()
                success = True
                break
            except Exception as e:
                print(f"Error fetching timezone data: {e}")
                attempt += 1
                await asyncio.sleep(1)
                continue

        if not success:
            print("Failed to fetch timezone data after multiple attempts.")
            return
            

        total_offset = data['raw_offset'] + data['dst_offset']
        utc_seconds = time.time()
        local_seconds = utc_seconds + total_offset
        tm = time.localtime(local_seconds)
        
        RTC().datetime((tm[0], tm[1], tm[2], tm[6], tm[3], tm[4], tm[5], 0))
        print(f"Time set for {schedule.timezone}: {time.localtime()}")


        await run_schedule(schedule)
    except Exception as e:
        print(f"Error setting time and tasks: {e}")
        sys.print_exception(e)
            
schedule = loadSchedule()

print(f"Schedule loaded: {json.dumps(schedule)}")

with open('wifi_credentials.json', 'r') as f:
    wifi_credentials = json.load(f)

print(f"Connecting to {wifi_credentials['ssid']}...")
wlan = network.WLAN(network.WLAN.IF_STA)
wlan.active(True)
wlan.connect(wifi_credentials['ssid'], wifi_credentials['password'])
connection_timeout = 30
while connection_timeout > 0:
    status = wlan.status()
    if status != network.STAT_CONNECTING and status != network.STAT_IDLE:
        print(f"Connection status changed: {status}")
        break
    connection_timeout -= 1
    print('.', end='')
    time.sleep(1)

print('\n')
if wlan.isconnected():
    print('Connected to WiFi')
    print('Network config:', wlan.ifconfig())

    print("Creating tasks")
    asyncio.create_task(set_time_and_tasks(schedule))

    print("Starting asyncio event loop")
    Pin("LED", Pin.OUT).off()
    asyncio.run(app.start_server(port=80, debug=True))
else:
    print(f'Failed to connect to WiFi: {wlan.status()}')
   





    