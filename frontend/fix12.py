path = r'C:\Users\Bilal\Downloads\library-booking\library-booking\frontend\src\pages\SmartBooking.jsx'
content = open(path, encoding='utf-8').read()
old = '          roll_no: rollNo.toLowerCase(),\n          room_id: room.room_id,\n          room_name: room.name,'
new = '          roll_no: rollNo.toLowerCase(),\n          password: password,\n          room_id: room.room_id,\n          room_name: room.name,'
content = content.replace(old, new)
open(path, 'w', encoding='utf-8').write(content)
print('Done')
