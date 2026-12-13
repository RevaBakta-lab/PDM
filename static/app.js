const STATUS_LABELS = ['Belum dikerjakan', 'Sedang dikerjakan', 'Siap', 'Selesai'];
const TEAM_ROLES = ['Desain', 'Caption', 'Dokumentasi', 'Video', 'Upload'];
const CATEGORY_CLASS = {
  'Hari raya': 'kat-raya',
  'Peringatan': 'kat-peringatan',
  'Publikasi': 'kat-publikasi',
  'Dokumentasi': 'kat-dokumentasi',
  'Konten sosmed': 'kat-sosmed',
  'Dokumentasi mingguan': 'kat-mingguan',
  'Live report': 'kat-live'
};

const el = id => document.getElementById(id);
const today = new Date();
today.setHours(0, 0, 0, 0);

let agendas = [];
const debounceTimers = new Map();

async function apiRequest(url, options = {}) {
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || 'Terjadi kesalahan pada server');
  }
  return data;
}

async function loadAgendas() {
  const data = await apiRequest('/api/agendas');
  agendas = data.agendas || [];
  renderAgendaList();
}

function scheduleAgendaPatch(agendaId, payload) {
  if (debounceTimers.has(agendaId)) {
    clearTimeout(debounceTimers.get(agendaId));
  }
  const timer = setTimeout(async () => {
    debounceTimers.delete(agendaId);
    try {
      const data = await apiRequest(`/api/agendas/${agendaId}`, {
        method: 'PATCH',
        body: JSON.stringify(payload)
      });
      const idx = agendas.findIndex(item => item.id === agendaId);
      if (idx !== -1 && data.agenda) {
        agendas[idx] = data.agenda;
      }
    } catch (err) {
      console.error(err);
    }
  }, 300);
  debounceTimers.set(agendaId, timer);
}

function parseDate(dateStr) {
  return new Date(`${dateStr}T00:00`);
}

function formatDate(date, options = { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }) {
  return date.toLocaleDateString('id-ID', options);
}

function createEl(tag, text = '', className = '') {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function filterEvents(events) {
  const query = el('fq').value.trim().toLowerCase();
  const selectedMonth = el('fb').value;
  const selectedCategory = el('fk').value;
  const selectedStatus = el('fs').value;

  return events.filter(event => {
    const daysLeft = Math.round((parseDate(event.t) - today) / 864e5);

    if (selectedMonth) {
      if (!event.t.startsWith(selectedMonth)) return false;
    } else if (daysLeft < 0 && (event.is_holiday || event.s === 3)) {
      return false;
    }

    if (selectedCategory && event.k !== selectedCategory) return false;
    if (selectedStatus !== '' && String(event.s) !== selectedStatus) return false;

    if (query) {
      const membersText = (event.anggota || []).map(m => `${m.name} ${m.role}`).join(' ');
      const haystack = `${event.n} ${event.k} ${event.pic || ''} ${event.cat || ''} ${membersText}`.toLowerCase();
      if (!haystack.includes(query)) return false;
    }

    return true;
  });
}

function buildDeadlineBadge(event) {
  const eventDate = parseDate(event.t);
  const daysLeft = Math.round((eventDate - today) / 864e5);
  const isDone = event.s === 3;

  const deadlineDate = new Date(eventDate);
  deadlineDate.setDate(deadlineDate.getDate() - (event.is_holiday ? 3 : 0));

  let label = 'Selesai';
  if (!isDone) {
    const countdown = daysLeft < 0 ? 'Terlewat' : daysLeft === 0 ? 'Hari ini' : `${daysLeft} hari lagi`;
    const prefix = event.is_holiday ? 'Desain' : 'Tenggat';
    label = `${countdown} · ${prefix} ${formatDate(deadlineDate, { day: 'numeric', month: 'short' })}`;
  }

  const stateClass = isDone ? 'dl-badge--done' : daysLeft <= 7 ? 'dl-badge--urgent' : '';
  return createEl('span', label, `dl-badge ${stateClass}`.trim());
}

function buildTeamSection(event) {
  const box = createEl('div', '', 'team-box');
  const countLabel = createEl('div', '', 'mut');
  const chipsContainer = createEl('div', '', 'team-chips');
  const form = createEl('div', '', 'team-form');

  const nameInput = createEl('input');
  nameInput.placeholder = 'Nama anggota';
  nameInput.setAttribute('aria-label', 'Nama anggota');

  const roleSelect = createEl('select');
  roleSelect.setAttribute('aria-label', 'Tugas anggota');
  TEAM_ROLES.forEach(role => roleSelect.add(new Option(role)));

  const addBtn = createEl('button', '+');
  addBtn.type = 'button';
  addBtn.title = 'Tambah anggota';
  addBtn.setAttribute('aria-label', 'Tambah anggota');

  const renderChips = () => {
    const members = event.anggota || [];
    countLabel.textContent = `Anggota tim (${members.length})`;
    chipsContainer.textContent = '';
    chipsContainer.style.display = members.length ? 'flex' : 'none';

    members.forEach((member, index) => {
      const chip = createEl('button', `${member.name} · ${member.role} ×`, 'chip');
      chip.type = 'button';
      chip.title = 'Hapus anggota';
      chip.onclick = async () => {
        try {
          await apiRequest(`/api/agendas/${event.id}/members/${member.id}`, {
            method: 'DELETE'
          });
          members.splice(index, 1);
          renderChips();
        } catch (err) {
          alert(err.message);
        }
      };
      chipsContainer.append(chip);
    });
  };

  const addMember = async () => {
    const name = nameInput.value.trim();
    if (!name) return;
    addBtn.disabled = true;
    try {
      const data = await apiRequest(`/api/agendas/${event.id}/members`, {
        method: 'POST',
        body: JSON.stringify({ name, role: roleSelect.value })
      });
      if (!event.anggota) event.anggota = [];
      event.anggota.push(data.member);
      nameInput.value = '';
      renderChips();
      nameInput.focus();
    } catch (err) {
      alert(err.message);
    } finally {
      addBtn.disabled = false;
    }
  };

  addBtn.onclick = addMember;
  nameInput.onkeydown = e => {
    if (e.key === 'Enter') addMember();
  };

  form.append(nameInput, roleSelect, addBtn);
  box.append(countLabel, chipsContainer, form);
  renderChips();
  return box;
}

function createAgendaCard(event) {
  const isDone = event.s === 3;
  const cardClass = `card ${CATEGORY_CLASS[event.k] || 'kat-agenda'}${isDone ? ' card--done' : ''}`;
  const card = createEl('article', '', cardClass);

  // Top badges
  const topRow = createEl('div', '', 'card__top');
  topRow.append(createEl('span', event.k, 'cat-badge'), buildDeadlineBadge(event));
  card.append(topRow);

  // Title & date
  const titleBox = createEl('div', '', 'card__title');
  titleBox.append(createEl('h2', event.n), createEl('div', formatDate(parseDate(event.t)), 'mut'));
  card.append(titleBox);

  // Status & PIC
  const statusRow = createEl('div', '', 'status-row');
  const statusSelect = createEl('select', '', 'status-select');
  STATUS_LABELS.forEach((label, idx) => statusSelect.add(new Option(label, idx)));
  statusSelect.value = event.s;
  statusSelect.dataset.status = event.s;
  statusSelect.setAttribute('aria-label', 'Status');

  const picInput = createEl('input');
  picInput.value = event.pic || '';
  picInput.placeholder = 'Penanggung jawab';
  picInput.setAttribute('aria-label', 'Penanggung jawab');

  statusSelect.onchange = async () => {
    const newStatus = Number(statusSelect.value);
    event.s = newStatus;
    try {
      await apiRequest(`/api/agendas/${event.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status: newStatus })
      });
      renderAgendaList();
    } catch (err) {
      alert(err.message);
    }
  };

  picInput.oninput = () => {
    event.pic = picInput.value;
    scheduleAgendaPatch(event.id, { pic: event.pic, notes: event.cat });
  };

  statusRow.append(statusSelect, picInput);
  card.append(statusRow);

  // Team
  card.append(buildTeamSection(event));

  // Notes
  const notes = createEl('textarea', '', 'notes');
  notes.placeholder = 'Catatan atau link Drive...';
  notes.setAttribute('aria-label', 'Catatan atau link');
  notes.value = event.cat || '';
  if (notes.value) notes.classList.add('has-value');
  notes.oninput = () => {
    notes.classList.toggle('has-value', Boolean(notes.value));
    event.cat = notes.value;
    scheduleAgendaPatch(event.id, { pic: event.pic, notes: event.cat });
  };
  card.append(notes);

  // Delete custom agenda
  if (!event.is_holiday) {
    const footer = createEl('div', '', 'card__foot');
    const deleteBtn = createEl('button', 'Hapus agenda', 'btn-del');
    deleteBtn.type = 'button';
    deleteBtn.onclick = async () => {
      try {
        await apiRequest(`/api/agendas/${event.id}`, { method: 'DELETE' });
        agendas = agendas.filter(entry => entry.id !== event.id);
        renderAgendaList();
      } catch (err) {
        alert(err.message);
      }
    };
    footer.append(deleteBtn);
    card.append(footer);
  }

  return card;
}

function updateProgress(total, completed) {
  const percent = total ? Math.round((completed / total) * 100) : 0;
  el('ringkas').textContent = total
    ? `Menampilkan ${total} agenda · ${completed} selesai`
    : 'Tidak ada agenda ditemukan';
  el('prog-fill').style.width = `${percent}%`;
  el('prog-pct').textContent = `${percent}%`;
}

function renderAgendaList() {
  const visibleEvents = filterEvents(agendas);
  const listEl = el('list');
  listEl.textContent = '';

  let completedCount = 0;
  for (const event of visibleEvents) {
    if (event.s === 3) completedCount++;
    listEl.append(createAgendaCard(event));
  }

  if (!visibleEvents.length) {
    listEl.append(createEl('div', 'Tidak ada agenda untuk filter atau pencarian ini.', 'empty'));
  }

  updateProgress(visibleEvents.length, completedCount);
}

function initFiltersAndActions() {
  const monthSelect = el('fb');
  monthSelect.add(new Option('Agenda mendatang', ''));
  for (let i = -1; i < 12; i++) {
    const date = new Date(2027, i, 1);
    const value = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
    monthSelect.add(new Option(formatDate(date, { month: 'long', year: 'numeric' }), value));
  }

  const statusSelect = el('fs');
  STATUS_LABELS.forEach((label, idx) => statusSelect.add(new Option(label, idx)));

  ['fb', 'fk', 'fs'].forEach(id => {
    el(id).onchange = renderAgendaList;
  });
  el('fq').oninput = renderAgendaList;

  const openAddPanel = () => {
    const panel = el('add-panel');
    panel.open = true;
    panel.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setTimeout(() => el('nn').focus(), 200);
  };

  el('btn-new').onclick = openAddPanel;
  el('hero-add').onclick = openAddPanel;
  el('mob-add').onclick = openAddPanel;
  el('close-strip').onclick = () => el('strip')?.remove();

  el('mob-search').onclick = () => {
    const searchInput = el('fq');
    searchInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
    setTimeout(() => searchInput.focus(), 200);
  };

  const resetFilters = () => {
    el('fq').value = '';
    el('fb').value = '';
    el('fk').value = '';
    el('fs').value = '';
    renderAgendaList();
  };

  el('btn-reset').onclick = resetFilters;
  el('mob-reset').onclick = () => {
    resetFilters();
    el('list').scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  el('add').onclick = async () => {
    const title = el('nn').value.trim();
    const eventDate = el('nt').value;
    if (!title || !eventDate) return;

    const repeatWeeks = Math.min(52, Math.max(1, Number(el('nu').value) || 1));
    const category = el('nk').value;
    const addButton = el('add');
    addButton.disabled = true;

    try {
      await apiRequest('/api/agendas', {
        method: 'POST',
        body: JSON.stringify({
          title,
          category,
          event_date: eventDate,
          repeat_weeks: repeatWeeks
        })
      });
      el('nu').value = '';
      el('nn').value = '';
      await loadAgendas();
    } catch (err) {
      alert(err.message);
    } finally {
      addButton.disabled = false;
    }
  };
}

initFiltersAndActions();
loadAgendas().catch(err => {
  el('ringkas').textContent = `Gagal memuat data: ${err.message}`;
});
