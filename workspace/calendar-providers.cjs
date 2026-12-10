'use strict';
const { fail, text, time } = require('./calendar-rules.cjs');
const GOOGLE='https://www.googleapis.com/calendar/v3', GRAPH='https://graph.microsoft.com/v1.0';
function providerInstant(value){
  if(typeof value!=='string'||!/^\d{4}-\d\d-\d\dT(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,7})?(?:Z|[+-](?:0\d|1[0-4]):[0-5]\d)$/.test(value)||!Number.isFinite(Date.parse(value))||new Date(value.slice(0,10)).toISOString().slice(0,10)!==value.slice(0,10))fail('The calendar returned an invalid timestamp.',502,'calendar_unavailable');
  return Date.parse(value);
}
const DEFINITIONS=Object.freeze({
  google:{auth:'https://accounts.google.com/o/oauth2/v2/auth',token:'https://oauth2.googleapis.com/token',scope:'https://www.googleapis.com/auth/calendar.events https://www.googleapis.com/auth/calendar.calendarlist.readonly https://www.googleapis.com/auth/calendar.freebusy'},
  microsoft:{auth:'https://login.microsoftonline.com/common/oauth2/v2.0/authorize',token:'https://login.microsoftonline.com/common/oauth2/v2.0/token',scope:'offline_access https://graph.microsoft.com/Calendars.ReadWrite'}
});
function createProviders({ origin, configurations={}, fetchImpl=globalThis.fetch, now=Date.now }) {
  const configured = id => !!DEFINITIONS[id] && typeof configurations[id]?.clientId==='string' && !!configurations[id].clientId && typeof configurations[id]?.clientSecret==='string' && !!configurations[id].clientSecret;
  function config(id) { if(!configured(id))fail('This calendar provider needs server setup before you can connect.',503,'calendar_setup_required'); return {...DEFINITIONS[id],...configurations[id]}; }
  const redirectUri=origin+'/calendar/oauth/callback';
  async function request(url, options={}) {
    const controller=new AbortController(), timer=setTimeout(()=>controller.abort(),8000);let reader;
    try {
      const response=await fetchImpl(url,{...options,redirect:'error',signal:controller.signal});
      if(response.redirected)fail('The calendar provider returned an unexpected response.',502,'calendar_unavailable');
      if(response.status===204)return {status:204,data:null};
      if(!response.body?.getReader)fail('The calendar provider response was incomplete.',502,'calendar_unavailable');
      reader=response.body.getReader();const chunks=[];let count=0;
      while(true){const part=await reader.read();if(part.done)break;count+=part.value.byteLength;if(count>1024*1024)fail('The calendar response was too large. Try a smaller range.',502,'calendar_unavailable');chunks.push(part.value);}
      let data;try{data=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(Buffer.concat(chunks)));}catch(_){fail('The calendar provider response was incomplete.',502,'calendar_unavailable');}
      return {status:response.status,data};
    }catch(error){if(error.code==='calendar_unavailable')throw error;fail('The calendar request could not be confirmed. Check its status before retrying.',502,'calendar_unavailable');}
    finally{clearTimeout(timer);controller.abort();if(reader){try{await reader.cancel();}catch(_){}reader.releaseLock();}}
  }
  async function token(id, fields, previous) {
    const c=config(id),body=new URLSearchParams({client_id:c.clientId,client_secret:c.clientSecret,...fields});
    if(id==='microsoft')body.set('scope',c.scope);
    const r=await request(c.token,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:body.toString()});
    const d=r.data;
    if(r.status!==200 || typeof d?.access_token!=='string' || d.access_token.length>16384 || !d.access_token || !Number.isFinite(d.expires_in) || d.expires_in<1 || d.expires_in>86400 || (d.token_type||'').toLowerCase()!=='bearer')fail('Calendar access could not be renewed. Reconnect the calendar.',409,'calendar_reconnect_required');
    const refresh=d.refresh_token||previous?.refreshToken;
    if(typeof refresh!=='string'||!refresh||refresh.length>16384)fail('Offline calendar access was not granted. Reconnect and allow calendar access.',409,'calendar_reconnect_required');
    if(d.scope!==undefined){const scopes=d.scope.split(' ');const required=id==='google'?c.scope.split(' '):['Calendars.ReadWrite'];if(required.some(s=>!scopes.includes(s)&&!scopes.includes('https://graph.microsoft.com/'+s)))fail('The required calendar access was not granted.',409,'calendar_reconnect_required');}
    return {accessToken:d.access_token,refreshToken:refresh,expiresAt:now()+d.expires_in*1000};
  }
  async function api(id,tokens,path,method='GET',body) {
    const r=await request((id==='google'?GOOGLE:GRAPH)+path,{method,headers:{Authorization:'Bearer '+tokens.accessToken,Accept:'application/json','Content-Type':'application/json',...(id==='microsoft'?{Prefer:'outlook.timezone="UTC", IdType="ImmutableId"'}:{})},...(body===undefined?{}:{body:JSON.stringify(body)})});
    if(r.status===401||r.status===403)fail('Calendar access was denied. Reconnect with the required permissions.',409,'calendar_reconnect_required');
    if(r.status<200||r.status>=300)fail('The calendar provider could not confirm the operation.',502,'calendar_unavailable');
    return r.data;
  }
  function validateEvent(id,d,booking) {
    const a=booking.appointment;
    const starts=id==='google'?d?.start?.dateTime:utc(d?.start);
    const ends=id==='google'?d?.end?.dateTime:utc(d?.end);
    if(!d || typeof d.id!=='string'||!d.id||d.id.length>2048 || providerInstant(starts)!==time(a.startAt) || providerInstant(ends)!==time(a.endAt) || (id==='google'?(d.status!=='confirmed'||d.extendedProperties?.private?.panelreplyBooking!==booking.id):d.isCancelled!==false||d.transactionId!==booking.id))fail('The returned appointment did not match the requested booking. Review the calendar.',502,'calendar_unavailable');
    if(d.attendees!==undefined&&!Array.isArray(d.attendees))fail('The event attendees could not be confirmed.',502,'calendar_unavailable');
    return {eventId:d.id,hasAttendees:!!d.attendees?.length};
  }
  function utc(value) { if(!value||value.timeZone!=='UTC'||typeof value.dateTime!=='string')fail('The calendar time zone could not be confirmed.',502,'calendar_unavailable');return value.dateTime.replace(/Z$/,'')+'Z'; }
  return {
    configured,
    authorize(id,state,challenge){const c=config(id),u=new URL(c.auth);for(const[k,v]of Object.entries({client_id:c.clientId,response_type:'code',redirect_uri:redirectUri,scope:c.scope,state,code_challenge:challenge,code_challenge_method:'S256'}))u.searchParams.set(k,v);if(id==='google'){u.searchParams.set('access_type','offline');u.searchParams.set('prompt','consent');}else{u.searchParams.set('response_mode','query');u.searchParams.set('prompt','select_account');}return u.href;},
    exchange:(id,code,verifier)=>token(id,{grant_type:'authorization_code',code,code_verifier:verifier,redirect_uri:redirectUri}),
    refresh:(id,previous)=>token(id,{grant_type:'refresh_token',refresh_token:previous.refreshToken},previous),
    async calendars(id,tokens){
      const d=await api(id,tokens,id==='google'?'/users/me/calendarList?minAccessRole=writer&maxResults=250':'/me/calendars?$select=id,name,canEdit&$top=100');
      const rows=id==='google'?d?.items:d?.value;if(!Array.isArray(rows)||rows.length>250||d?.nextPageToken||d?.['@odata.nextLink'])fail('Too many calendars to list safely. Use an account with fewer calendars.',409,'calendar_list_limit');
      return rows.filter(r=>id==='google'?['owner','writer'].includes(r.accessRole)&&!r.deleted:r.canEdit===true).map(r=>({id:text(r.id,2048),name:text(id==='google'?r.summary:r.name,300)}));
    },
    async busy(id,tokens,calendarId,start,end){
      if(id==='google'){
        const d=await api(id,tokens,'/freeBusy','POST',{timeMin:new Date(start).toISOString(),timeMax:new Date(end).toISOString(),items:[{id:calendarId}]});
        const c=d?.calendars?.[calendarId];if(!c||c.errors?.length||!Array.isArray(c.busy)||c.busy.length>2000)fail('Calendar availability could not be confirmed.',502,'calendar_unavailable');
        return c.busy.map(x=>{const a=providerInstant(x.start),b=providerInstant(x.end);if(b<=a)fail('Invalid calendar availability.',502,'calendar_unavailable');return[a,b];});
      }
      const q=new URLSearchParams({startDateTime:new Date(start).toISOString(),endDateTime:new Date(end).toISOString(),'$select':'id,start,end,showAs,isCancelled','$top':'1000'});
      const d=await api(id,tokens,'/me/calendars/'+encodeURIComponent(calendarId)+'/calendarView?'+q);
      if(!Array.isArray(d?.value)||d.value.length>1000||d['@odata.nextLink'])fail('Calendar availability exceeds this check limit.',502,'calendar_unavailable');
      return d.value.filter(x=>!x.isCancelled&&x.showAs!=='free').map(x=>{const a=providerInstant(utc(x.start)),b=providerInstant(utc(x.end));if(b<=a)fail('Invalid calendar availability.',502,'calendar_unavailable');return[a,b];});
    },
    async create(id,tokens,calendarId,booking){
      const a=booking.appointment;
      const path=id==='google'?'/calendars/'+encodeURIComponent(calendarId)+'/events?sendUpdates=none':'/me/calendars/'+encodeURIComponent(calendarId)+'/events';
      const body=id==='google'?{id:booking.id.replace(/-/g,''),summary:a.title,start:{dateTime:a.startAt},end:{dateTime:a.endAt},extendedProperties:{private:{panelreplyBooking:booking.id}},reminders:{useDefault:false},visibility:'private'}
        :{subject:a.title,start:{dateTime:a.startAt.slice(0,-1),timeZone:'UTC'},end:{dateTime:a.endAt.slice(0,-1),timeZone:'UTC'},transactionId:booking.id,sensitivity:'private',isReminderOn:false,showAs:'busy'};
      return validateEvent(id,await api(id,tokens,path,'POST',body),booking);
    },
    async inspect(id,tokens,calendarId,booking){
      const eventId=booking.eventId||(id==='google'?booking.id.replace(/-/g,''):null);
      if(!eventId)fail('The result is uncertain. Check Outlook before taking another booking action.',409,'calendar_review_required');
      const path=id==='google'?'/calendars/'+encodeURIComponent(calendarId)+'/events/':'/me/calendars/'+encodeURIComponent(calendarId)+'/events/';
      const d=await api(id,tokens,path+encodeURIComponent(eventId));return validateEvent(id,d,booking);
    },
    async cancel(id,tokens,calendarId,booking){
      const existing=await this.inspect(id,tokens,calendarId,booking);
      if(existing.hasAttendees)fail('This event now has attendees. Cancel it in your calendar app so you can review its notifications.',409,'calendar_review_required');
      const path=id==='google'?'/calendars/'+encodeURIComponent(calendarId)+'/events/'+encodeURIComponent(booking.eventId)+'?sendUpdates=none':'/me/calendars/'+encodeURIComponent(calendarId)+'/events/'+encodeURIComponent(booking.eventId);
      await api(id,tokens,path,'DELETE');return {cancelled:true};
    }
  };
}
function configurationFromEnv(env) {
  if(env.CALLBACK_CALENDAR_ENABLED!=='true')return null;
  const configurations={};for(const[id,prefix]of [['google','GOOGLE'],['microsoft','MICROSOFT']]){
    const clientId=env['CALLBACK_'+prefix+'_CLIENT_ID'],clientSecret=env['CALLBACK_'+prefix+'_CLIENT_SECRET'];
    if(clientId||clientSecret){if(!clientId||!clientSecret||clientId.length>1000||clientSecret.length>4000)throw Error('Complete the calendar provider configuration.');configurations[id]={clientId,clientSecret};}
  }
  return {encryptionKey:env.CALLBACK_CALENDAR_ENCRYPTION_KEY,configurations};
}
module.exports={createProviders,configurationFromEnv};
