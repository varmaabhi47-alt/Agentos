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
    const status = await api('/api/status');
    const [tasks, approvals] = await Promise.all([api('/api/tasks'), api('/api/approvals')]);
    connection.textContent = 'API connected';
    connection.className = 'status-pill status-ok';
    $('system-label').textContent = status.database === 'ready' ? 'Backend ready' : 'Database unavailable';
    $('system-detail').textContent = status.environment || 'Connected';
    $('queued-count').textContent = String(tasks.tasks.filter((t) => t.status === 'queued').length);
    $('approval-count').textContent = String(approvals.approvals.length);
    renderTasks(tasks.tasks);
    renderApprovals(approvals.approvals);
    submitButton.disabled = true;
    $('form-message').textContent = status.database === 'ready' ? 'Connected in read-only mode. Task submission stays disabled until secure user authentication is implemented.' : 'D1 database is not ready.';
  } catch (error) {
    setDisconnected(error.message);
  }
}

$('task-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const description = $('task-input').value.trim();
  if (!description) return;
  submitButton.disabled = true;
  $('form-message').textContent = 'Task submission is not enabled in the browser yet.';
  submitButton.disabled = true;
  return;
  /* Future authenticated submission handler intentionally not enabled. */
  $('form-message').textContent = 'Submitting task to the API…';
  try {
    await api('/api/tasks', { method: 'POST', body: JSON.stringify({ description }) });
    $('task-input').value = '';
    $('form-message').textContent = 'Task queued. It has not been executed.';
    await refresh();
  } catch (error) {
    $('form-message').textContent = error.message;
  } finally {
    submitButton.disabled = false;
  }
});

if (API_BASE) refresh();
else setDisconnected();
