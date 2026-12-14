import './styles.css';

const API_BASE = (import.meta.env.VITE_AGENTOS_API_URL || '').replace(/\/$/, '');
const $ = (id) => document.getElementById(id);
const connection = $('connection');
const submitButton = $('submit-task');

function setDisconnected(message = 'API not connected') {
  connection.textContent = message;
  connection.className = 'status-pill status-warn';
  $('system-label').textContent = 'Backend unavailable';
  $('system-detail').textContent = 'Showing connection state only';
  $('queued-count').textContent = '—';
  $('approval-count').textContent = '—';
  $('tasks-list').textContent = 'Waiting for API connection. No task data is being fabricated.';
  $('approvals-list').textContent = 'Approval requests will appear here when the backend is connected.';
  submitButton.disabled = true;
  $('form-message').textContent = 'Connect the API to enable task submission.';
}

async function api(path, options = {}) {
  if (!API_BASE) throw new Error('API URL is not configured.');
  const headers = { ...(options.headers || {}) };
  if (options.body) headers['Content-Type'] = 'application/json';
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `API request failed (${response.status})`);
  return data;
}

function renderTasks(tasks) {
  const root = $('tasks-list');
  root.replaceChildren();
  if (!tasks.length) {
    root.textContent = 'No tasks have been queued yet.';
    root.className = 'empty-state';
    return;
  }
  root.className = '';
  tasks.forEach((task) => {
    const row = document.createElement('div');
    row.className = 'task-row';
    const title = document.createElement('strong');
    title.textContent = task.description;
    const detail = document.createElement('small');
    detail.textContent = `${task.status} · ${new Date(task.created_at).toLocaleString()}`;
    row.append(title, detail);
    root.append(row);
  });
}

function renderApprovals(items) {
  const root = $('approvals-list');
  root.replaceChildren();
  if (!items.length) {
    root.textContent = 'No pending approval requests.';
    root.className = 'empty-state';
    return;
  }
  root.className = '';
  items.forEach((item) => {
    const row = document.createElement('div');
    row.className = 'approval-row';
    const title = document.createElement('strong');
    title.textContent = item.action_summary;
    const detail = document.createElement('small');
    detail.textContent = `Requested: ${new Date(item.created_at).toLocaleString()}`;
    row.append(title, detail);
    root.append(row);
  });
}

async function refresh() {
  try {
    const [status, catalog] = await Promise.all([api('/api/status'), api('/api/agents')]);
    connection.textContent = 'API reachable';
    connection.className = 'status-pill status-ok';
    $('system-label').textContent = status.database === 'ready' ? 'Backend ready' : 'Database unavailable';
    $('system-detail').textContent = status.execution === 'disabled'
      ? `${catalog.agents.length} agent roles registered · execution disabled`
      : 'Connected';
    $('queued-count').textContent = 'Private';
    $('approval-count').textContent = 'Private';
    $('tasks-list').textContent = 'Task data is protected. Secure user sign-in is required before the dashboard can display private tasks.';
    $('tasks-list').className = 'empty-state';
    $('approvals-list').textContent = 'Approval data is protected. Secure user sign-in is required before the dashboard can display private approvals.';
    $('approvals-list').className = 'empty-state';
    submitButton.disabled = true;
    $('form-message').textContent = 'Dashboard is in read-only mode until secure user authentication is implemented.';
  } catch (error) {
    setDisconnected(error.message);
  }
}

$('task-form').addEventListener('submit', (event) => {
  event.preventDefault();
  $('form-message').textContent = 'Task submission is disabled until secure user authentication is implemented.';
});

if (API_BASE) refresh();
else setDisconnected();
