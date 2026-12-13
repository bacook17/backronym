"use strict";
(() => {
  const args = new URLSearchParams(location.search);
  history.replaceState(null,'',location.pathname);
  const state = args.get('state'), code = args.get('code');
  const status = document.getElementById('status');
  status.textContent = 'No active connection found. Try connecting again from the original tab.';
  if (!/^[A-Za-z0-9_-]{43}$/.test(state||'') || args.getAll('state').length!==1) return;
  if (args.has('error')) {
    status.textContent = 'Sign-in was not completed. Return to BACKRONYM to try again.';
    const channel = new BroadcastChannel('backronym-'+state);
    // Report only the failed attempt, even if the URL also contains a code.
    channel.postMessage({state});
    channel.close();
    return;
  }
  if (!code || code.length>2048 || args.getAll('code').length!==1) return;
  const channel = new BroadcastChannel('backronym-'+state);
  channel.onmessage = ({data})=>{
    if (data?.received) {
      status.textContent = 'Authorization returned to BACKRONYM.';
      channel.close();
      window.close();
    }
  };
  status.textContent = 'Returning authorization…';
  channel.postMessage({state,code});
  setTimeout(()=>{
    if (status.textContent==='Returning authorization…')
      status.textContent = 'The original tab didn’t respond. Return there and connect again.';
    channel.close();
  },15000);
})();
