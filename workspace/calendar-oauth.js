(() => {
  'use strict';
  const query=new URLSearchParams(location.search),state=query.get('state'),code=query.get('code'),error=query.get('error');
  history.replaceState(null,'','/calendar/oauth/callback');
  async function complete(){
    if(error||!state||!code)throw Error('Calendar access was not granted. Return to settings to try again.');
    const r=await fetch('/api/session',{credentials:'same-origin',cache:'no-store'});if(!r.ok)throw Error('Your sign-in expired. Sign in and start the calendar connection again.');const session=await r.json();
    if(typeof session.csrfToken!=='string'||session.product?.id!=='callback')throw Error('The signed-in Callback workspace could not be confirmed.');
    const result=await fetch('/api/calendar/oauth/complete',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrfToken,'X-Workspace-Session':session.csrfToken},body:JSON.stringify({state,code})});
    if(!result.ok)throw Error('The calendar connection could not be completed. Return to settings and start again.');
    location.replace('/calendar');
  }
  complete().catch(e=>{document.getElementById('oauth-status').textContent=e.message;});
})();
