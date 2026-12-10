'use strict';
const crypto = require('node:crypto');
class CalendarError extends Error { constructor(message, status = 400, code = 'invalid_calendar') { super(message); this.status = status; this.code = code; } }
const fail = (message, status, code) => { throw new CalendarError(message, status, code); };
const MINUTE = 60000, DAY = 86400000;
const PROVIDERS = Object.freeze(['google', 'microsoft', 'ics']);
function shape(value, keys) { if (!value || typeof value !== 'object' || Array.isArray(value) || Object.keys(value).length !== keys.length || keys.some(k => !Object.hasOwn(value, k))) fail('Check the calendar fields.'); }
function text(value, max, required = true) { if (typeof value !== 'string' || value.length > max || !value.isWellFormed() || /[\u0000-\u001f\u007f]/.test(value) || (required && !value.trim())) fail('Check the calendar text.'); return value.trim(); }
function time(value) { if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$/.test(value) || !Number.isFinite(Date.parse(value)) || new Date(value).toISOString() !== value) fail('Choose a valid appointment time.'); return Date.parse(value); }
function date(value) { if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\d$/.test(value) || !Number.isFinite(Date.parse(value)) || new Date(value).toISOString().slice(0,10) !== value) fail('Choose a valid date.'); return value; }
function settings(value) {
  shape(value, ['timeZone','durationMinutes','bufferMinutes','workingDays','dayStart','dayEnd','minNoticeMinutes','maxAdvanceDays']);
  if (!require('./callback-tasks.cjs').validTimeZone(value.timeZone)) fail('Choose a named time zone.');
  for (const [key, min, max] of [['durationMinutes',15,480],['bufferMinutes',0,120],['minNoticeMinutes',0,10080],['maxAdvanceDays',1,180]]) if (!Number.isInteger(value[key]) || value[key] < min || value[key] > max) fail('Check the appointment duration, buffer and booking window.');
  if (value.durationMinutes % 15 || !Array.isArray(value.workingDays) || !value.workingDays.length || value.workingDays.length > 7 || new Set(value.workingDays).size !== value.workingDays.length || value.workingDays.some(d => !Number.isInteger(d) || d < 0 || d > 6)) fail('Choose working days and a duration in 15-minute steps.');
  for (const key of ['dayStart','dayEnd']) if (typeof value[key] !== 'string' || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value[key])) fail('Choose working hours.');
  if (value.dayStart >= value.dayEnd) fail('Working hours must end later on the same day.');
  return { ...value, workingDays: [...value.workingDays].sort() };
}
function local(at, zone) {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: zone, year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23' }).formatToParts(at);
  const p = Object.fromEntries(parts.map(x=>[x.type,x.value])); return { date: `${p.year}-${p.month}-${p.day}`, clock: `${p.hour}:${p.minute}` };
}
function within(start, config, now) {
  const end = start + config.durationMinutes * MINUTE, a = local(start, config.timeZone), b = local(end, config.timeZone);
  return start % (15 * MINUTE) === 0 && start >= now + config.minNoticeMinutes * MINUTE && start <= now + config.maxAdvanceDays * DAY && a.date === b.date && config.workingDays.includes(new Date(a.date).getUTCDay()) && a.clock >= config.dayStart && b.clock <= config.dayEnd;
}
const overlap = (a,b,c,d) => a < d && b > c;
function slots(day, config, now, busy = []) {
  date(day); const start = Date.parse(day) - DAY, result = [];
  if (Date.parse(day) < now - 2 * DAY || Date.parse(day) > now + (config.maxAdvanceDays + 2) * DAY) fail('Choose a date within your booking window.');
  for (let at = start; at < start + 3 * DAY; at += 15 * MINUTE) {
    if (local(at, config.timeZone).date !== day || !within(at,config,now)) continue;
    const end = at + config.durationMinutes * MINUTE, buffer = config.bufferMinutes * MINUTE;
    if (!busy.some(([a,b])=>overlap(at-buffer,end+buffer,a,b))) result.push({ startAt:new Date(at).toISOString(), endAt:new Date(end).toISOString() });
  }
  return result;
}
function appointment(input, config, now) {
  shape(input,['title','startAt']); const title = text(input.title,160), start = time(input.startAt);
  if (!within(start,config,now)) fail('Choose a time inside the saved booking rules.');
  return { title, startAt: new Date(start).toISOString(), endAt:new Date(start + config.durationMinutes * MINUTE).toISOString(), timeZone:config.timeZone };
}
function vault(encodedKey) {
  if (typeof encodedKey !== 'string' || !/^[a-f0-9]{64}$/.test(encodedKey)) fail('Calendar connections need secure server setup.',503,'calendar_setup_required');
  const key = Buffer.from(encodedKey,'hex');
  return {
    seal(value, context) { const iv=crypto.randomBytes(12), c=crypto.createCipheriv('aes-256-gcm',key,iv);c.setAAD(Buffer.from(context));const bytes=Buffer.concat([c.update(JSON.stringify(value),'utf8'),c.final()]);return [iv,c.getAuthTag(),bytes].map(b=>b.toString('base64url')).join('.'); },
    open(value, context) { try { const [iv,tag,bytes]=value.split('.').map(v=>Buffer.from(v,'base64url'));const c=crypto.createDecipheriv('aes-256-gcm',key,iv);c.setAAD(Buffer.from(context));c.setAuthTag(tag);return JSON.parse(Buffer.concat([c.update(bytes),c.final()]).toString('utf8')); } catch (_) { fail('Reconnect this calendar before using it.',409,'calendar_reconnect_required'); } }
  };
}
function ical(record) {
  const escape = value => value.replace(/\\/g,'\\\\').replace(/\r?\n/g,'\\n').replace(/,/g,'\\,').replace(/;/g,'\\;');
  const stamp = value => new Date(value).toISOString().replace(/[-:]/g,'').replace(/\.\d{3}/,'');
  const lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//PanelReply//Callback Calendar//EN','CALSCALE:GREGORIAN','BEGIN:VEVENT',
    'UID:'+record.id+'@panelreply','DTSTAMP:'+stamp(record.createdAt),'DTSTART:'+stamp(record.startAt),'DTEND:'+stamp(record.endAt),
    'SUMMARY:'+escape(record.title),'STATUS:TENTATIVE','DESCRIPTION:Availability has not been verified. Confirm this appointment with the contractor.','END:VEVENT','END:VCALENDAR'];
  return lines.map(line=>{let chunks=[],part='',bytes=0;for(const char of line){const n=Buffer.byteLength(char);if(bytes+n>75){chunks.push(part);part=' ';bytes=1;}part+=char;bytes+=n;}chunks.push(part);return chunks.join('\r\n');}).join('\r\n')+'\r\n';
}
module.exports={CalendarError,fail,shape,text,time,date,settings,local,within,overlap,slots,appointment,vault,ical,PROVIDERS,MINUTE,DAY};
