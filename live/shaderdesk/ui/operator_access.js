const OperatorAccess = (() => {
  const el = (tag, text) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    return node;
  };
  let enabled = false, operator = false, dialog, action, input, status, submitButton;

  async function session(path, body) {
    return fetch(path, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {})
    });
  }

  function render() {
    action.textContent = operator ? 'Operator' : 'Access';
    action.title = operator ? 'Close operator access' : 'Operator access';
    action.setAttribute('aria-haspopup', operator ? 'false' : 'dialog');
  }

  async function login(token) {
    if (submitButton.disabled) return;
    submitButton.disabled = true;
    try {
      const response = await session('/api/login', { token });
      if (response.ok) {
        operator = true;
        render();
        dialog.close();
      } else {
        const result = await response.json();
        status.textContent = result.error || 'Access denied';
      }
    } catch {
      status.textContent = 'The Desk is not responding';
    } finally {
      submitButton.disabled = false;
      input.value = '';
    }
  }

  function open() {
    if (!dialog.open) dialog.showModal();
    input.focus();
  }

  function mount() {
    document.body.classList.add('has-operator-control');
    const container = document.getElementById('access-actions');
    action = el('button');
    action.type = 'button';
    action.className = 'btn access-action';
    action.addEventListener('click', async () => {
      if (!operator) return open();
      try {
        if ((await session('/api/logout')).ok) {
          operator = false;
          render();
        }
      } catch {
        // The active session is preserved until access can be closed.
      }
    });
    container.append(action);

    dialog = el('dialog');
    dialog.className = 'dlg access-dialog';
    dialog.setAttribute('aria-labelledby', 'access-title');
    const title = el('h2', 'Operator access');
    title.id = 'access-title';
    const label = el('label', 'Operator token');
    input = el('input');
    input.type = 'password';
    input.autocomplete = 'current-password';
    input.required = true;
    input.maxLength = 128;
    label.append(input);
    submitButton = el('button', 'Enter');
    submitButton.type = 'submit';
    submitButton.className = 'btn pri';
    const cancel = el('button', 'Cancel');
    cancel.type = 'button';
    cancel.className = 'btn';
    cancel.addEventListener('click', () => dialog.close());
    status = el('p');
    status.setAttribute('role', 'status');
    const form = el('form');
    const actions = el('div');
    actions.className = 'dlg-actions';
    actions.append(cancel, submitButton);
    form.append(label, status, actions);
    form.addEventListener('submit', event => {
      event.preventDefault();
      login(input.value.trim());
    });
    dialog.append(title, form);
    document.body.append(dialog);
    render();
  }

  function fragmentToken() {
    const fragment = new URLSearchParams(location.hash.slice(1));
    const token = fragment.get('operator');
    if (token) history.replaceState(null, '', location.pathname + location.search);
    return token;
  }

  async function init() {
    const token = fragmentToken();
    let access;
    try {
      access = await (await fetch('/api/access')).json();
    } catch {
      return;
    }
    enabled = access.enabled;
    operator = access.operator;
    if (!enabled) return;
    mount();
    window.addEventListener('hashchange', () => fromQR(fragmentToken()));
    await fromQR(token);
  }

  async function fromQR(token) {
    if (token && !operator) {
      await login(token);
      if (!operator) open();
    }
  }

  return {
    init,
    get guest() { return enabled && !operator; },
    guard() {
      if (!enabled || operator) return true;
      open();
      return false;
    }
  };
})();
