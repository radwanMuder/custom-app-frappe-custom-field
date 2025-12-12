(() => {
  const FLAG = 'redir_profile_done';

  function onAppPath() {
    const p = location.pathname || '';
    return p === '/app' || p === '/app/' || p.startsWith('/app/');
  }

  function isEmployeeRole() {
    try {
      const roles = (frappe.boot && frappe.boot.user && frappe.boot.user.roles) || [];
      // Avoid redirecting system admins away from their own start pages
      const privileged = roles.includes('System Manager') || roles.includes('Administrator');
      return roles.includes('Employee') && !privileged;
    } catch (e) {
      return false;
    }
  }

  function go() {
    if (!onAppPath()) return;
    if (!window.frappe || !frappe.set_route || !frappe.boot) { setTimeout(go, 150); return; }
    if (sessionStorage.getItem(FLAG) === '1') return;
    const route = frappe.get_route ? frappe.get_route() : [];
    if (isEmployeeRole()) {
      sessionStorage.setItem(FLAG, '1');
      // If server set default_workspace, desk will land on it; this enforces route explicitly
      frappe.set_route('workspace', 'Company Dashboard');
      return;
    }
    if (route && route[0] === 'user-profile') return;
    sessionStorage.setItem(FLAG, '1');
    frappe.set_route('user-profile');
  }

  go();
})();
