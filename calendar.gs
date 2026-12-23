// Общий календарь в Google Sheets.
const ZONE = 'Asia/Atyrau';
const SHEET_NAME = 'Bookings';
const SCHEDULE = {
  'Арман': {days:[1,2,3,4,5,6], start:10, end:19},
  'Данияр': {days:[2,3,4,5,6,0], start:11, end:20},
  'Руслан': {days:[1,3,5,6,0], start:10, end:21}
};

function onOpen() {
  SpreadsheetApp.getUi().createMenu('Барбершоп')
    .addItem('Управление расписанием', 'openSchedule').addToUi();
}
function openSchedule() {
  const book = SpreadsheetApp.getActiveSpreadsheet();
  PropertiesService.getScriptProperties().setProperty('SHEET_ID', book.getId());
  sheet();
  SpreadsheetApp.getUi().showSidebar(HtmlService.createHtmlOutputFromFile('Admin')
    .setTitle('Расписание барбершопа'));
}
function sheet() {
  const id = PropertiesService.getScriptProperties().getProperty('SHEET_ID');
  if (!id) throw Error('Сначала откройте панель из таблицы.');
  const book = SpreadsheetApp.openById(id);
  let tab = book.getSheetByName(SHEET_NAME);
  if (!tab) {
    tab = book.insertSheet(SHEET_NAME);
    tab.appendRow(['Reference','Master','Date','Time','Minutes','Status','Expires']);
    tab.setFrozenRows(1);
  }
  return tab;
}
function withLock(fn) {
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try { return fn(); }
  finally { lock.releaseLock(); }
}
function json(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
function mins(t) {
  const a = String(t).split(':').map(Number);
  return a[0]*60+a[1];
}
function asText(value, format) {
  return value instanceof Date ? Utilities.formatDate(value, ZONE, format) : String(value);
}
function normalized(row) {
  return {reference:String(row[0]),master:String(row[1]),day:asText(row[2],'yyyy-MM-dd'),
    time:asText(row[3],'HH:mm'),minutes:Number(row[4]),status:String(row[5]),expires:Number(row[6])};
}
function records(tab) {
  return tab.getDataRange().getValues().slice(1).filter(r=>r[0]).map(normalized);
}
function active(r, now) {
  return r.status === 'confirmed' || r.status === 'blocked' || (r.status === 'pending' && r.expires > now);
}
function overlaps(r, master, day, start, duration) {
  return r.master === master && r.day === day && start < mins(r.time)+r.minutes && start+duration > mins(r.time);
}
function validDate(day) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return false;
  const d = new Date(day+'T12:00:00Z');
  return !isNaN(d.getTime()) && d.toISOString().slice(0,10) === day;
}
function validTime(t) {
  return /^([01]\d|2[0-3]):[0-5]\d$/.test(t);
}
function append(tab, master, day, time, duration, status, expires) {
  const reference = Utilities.getUuid().slice(0,8).toUpperCase();
  tab.getRange(tab.getLastRow()+1,1,1,7).setNumberFormat('@')
    .setValues([[reference,master,day,time,duration,status,expires || '']]);
  SpreadsheetApp.flush();
  return reference;
}
function doGet() {
  try {
    return withLock(()=>{
      const busy = records(sheet()).filter(r=>active(r,Date.now()))
        .map(r=>({master:r.master,day:r.day,time:r.time,minutes:r.minutes}));
      return json({busy});
    });
  } catch (e) { return json({error:'Calendar unavailable'}); }
}
function doPost(e) {
  try {
    const d = JSON.parse(e.postData.contents), m = SCHEDULE[d.master], n = Number(d.minutes);
    if (d.action !== 'hold' || !m || !validDate(d.day) || !validTime(d.time) ||
        ![30,45,60,75,90,105,120,135,150,165].includes(n)) return json({ok:false});
    const date = new Date(d.day+'T12:00:00Z'), start = mins(d.time);
    const nowKey = Utilities.formatDate(new Date(), ZONE, "yyyy-MM-dd'T'HH:mm");
    const limit = Utilities.formatDate(new Date(Date.now()+14*86400000), ZONE, 'yyyy-MM-dd');
    if (!m.days.includes(date.getUTCDay()) || d.day+'T'+d.time <= nowKey ||
        d.day >= limit || start < m.start*60 || start+n > m.end*60 || start%15 !== 0) return json({ok:false});
    return withLock(()=>{
      const tab = sheet();
      if (records(tab).some(r=>active(r,Date.now()) && overlaps(r,d.master,d.day,start,n))) return json({ok:false});
      return json({ok:true,reference:append(tab,d.master,d.day,d.time,n,'pending',Date.now()+20*60000)});
    });
  } catch (e) { return json({ok:false}); }
}
