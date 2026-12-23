// Google Apps Script. Укажите ID таблицы и разверните как веб-приложение.
const SHEET_ID = '';
const ZONE = 'Asia/Atyrau';
const SHEET_NAME = 'Bookings';
const SCHEDULE = {
  'Арман': {days:[1,2,3,4,5,6], start:10, end:19},
  'Данияр': {days:[2,3,4,5,6,0], start:11, end:20},
  'Руслан': {days:[1,3,5,6,0], start:10, end:21}
};
function json(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
function sheet() {
  const book = SpreadsheetApp.openById(SHEET_ID);
  let tab = book.getSheetByName(SHEET_NAME);
  if (!tab) {
    tab = book.insertSheet(SHEET_NAME);
    tab.appendRow(['Reference','Master','Date','Time','Minutes','Status','Expires']);
    tab.setFrozenRows(1);
  }
  return tab;
}
function mins(t) {
  const a = t.split(':').map(Number);
  return a[0]*60+a[1];
}
function active(row, now) {
  return row[5] === 'confirmed' || (row[5] === 'pending' && Number(row[6]) > now);
}
function records(tab) {
  return tab.getDataRange().getValues().slice(1);
}
function asText(value, format) {
  return value instanceof Date ? Utilities.formatDate(value, ZONE, format) : String(value);
}
function normalized(row) {
  return {master:String(row[1]),day:asText(row[2],'yyyy-MM-dd'),time:asText(row[3],'HH:mm'),minutes:Number(row[4])};
}
function doGet() {
  const lock = LockService.getScriptLock();
  try {
    lock.waitLock(10000);
    const now = Date.now();
    return json({busy:records(sheet()).filter(r=>active(r,now)).map(normalized)});
  } catch (e) {
    return json({error:'Calendar unavailable'});
  } finally {
    if (lock.hasLock()) lock.releaseLock();
  }
}
function doPost(e) {
  const lock = LockService.getScriptLock();
  try {
    const data = JSON.parse(e.postData.contents);
    const m = SCHEDULE[data.master];
    const n = Number(data.minutes);
    if (data.action !== 'hold' || !m || !/^\d{4}-\d{2}-\d{2}$/.test(data.day) ||
        !/^\d{2}:\d{2}$/.test(data.time) || ![30,45,60,75,90,105,120,135,150,165].includes(n)) {
      return json({ok:false});
    }
    const date = new Date(data.day+'T12:00:00Z');
    if (isNaN(date.getTime()) || date.toISOString().slice(0,10) !== data.day) return json({ok:false});
    const start = mins(data.time);
    const nowKey = Utilities.formatDate(new Date(), ZONE, "yyyy-MM-dd'T'HH:mm");
    const lastDay = new Date(Date.now()+14*86400000);
    const limit = Utilities.formatDate(lastDay, ZONE, 'yyyy-MM-dd');
    if (!m.days.includes(date.getUTCDay()) || data.day+'T'+data.time <= nowKey ||
        data.day >= limit || start < m.start*60 || start+n > m.end*60 ||
        start % 15 !== 0 || Number(data.time.slice(3)) >= 60) return json({ok:false});
    lock.waitLock(10000);
    const tab = sheet();
    const occupied = records(tab).filter(r=>active(r,Date.now())).map(normalized);
    if (occupied.some(b=>b.master===data.master && b.day===data.day &&
        start < mins(b.time)+b.minutes && start+n > mins(b.time))) return json({ok:false});
    const ref = Utilities.getUuid().slice(0,8).toUpperCase();
    const row = tab.getLastRow()+1;
    tab.getRange(row,1,1,7).setNumberFormat('@').setValues([[ref,data.master,data.day,data.time,n,'pending',Date.now()+20*60000]]);
    SpreadsheetApp.flush();
    return json({ok:true,reference:ref});
  } catch (e) {
    return json({ok:false});
  } finally {
    if (lock.hasLock()) lock.releaseLock();
  }
}
