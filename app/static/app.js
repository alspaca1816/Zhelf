'use strict';
const $ = (selector, root = document) => root.querySelector(selector);
const sources = ['journal_article', 'conference_paper', 'preprint', 'book', 'book_chapter', 'thesis', 'dataset', 'technical_report', 'webpage', 'other'];
const statuses = ['unread', 'reading', 'read', 'archived'];
const state = { areas: [], page: 1, pages: 0, editing: null, selected: null, request: 0, deleting: null };
const human = value => value.replaceAll('_', ' ').replace(/^./, char => char.toUpperCase());
function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}
function notice(message, error = false) {
  const node = $('#notice'); node.replaceChildren(document.createTextNode(message));
  node.classList.toggle('error', error); node.hidden = false;
}
function errorText(error) {
  let text = error.message || 'An unexpected error occurred.';
  if (Array.isArray(error.details)) text += '\n' + error.details.map(item => `${item.location.join(' → ')}: ${item.message}`).join('\n');
  if (error.details?.conflicts) text += '\n' + error.details.conflicts.map(item => `“${item.title}” matches ${item.matched_fields.join(' and ')} (ID: ${item.id})`).join('\n');
  return text;
}
async function api(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { 'Content-Type': 'application/json', ...options.headers } });
  if (response.status === 204) return null;
  let data;
  try { data = await response.json(); } catch { throw new Error(`Server returned an unreadable response (${response.status}).`); }
  if (!response.ok) { const error = new Error(data.error?.message || `Request failed (${response.status})`); error.details = data.error?.details; throw error; }
  return data;
}
function addOption(select, value, label) { const option = element('option', '', label); option.value = value; select.append(option); }
function populateAreas() {
  const select = $('#filter-area'); const selected = select.value;
  select.replaceChildren(); addOption(select, '', 'All disciplines');
  const checks = $('#form-areas'); checks.replaceChildren();
  for (const area of state.areas) {
    addOption(select, area.id, area.name);
    const label = element('label'); const checkbox = element('input'); checkbox.type = 'checkbox'; checkbox.name = 'area'; checkbox.value = area.id;
    label.append(checkbox, document.createTextNode(area.name)); checks.append(label);
  }
  select.value = selected;
}
async function loadStats() {
  const stats = await api('/api/stats');
  $('#stat-total').textContent = stats.total_entries;
  $('#stat-priority').textContent = stats.average_priority === null ? '—' : `${stats.average_priority} / 5`;
  $('#stat-unlinked').textContent = `${stats.without_doi_or_url} without a DOI or URL`;
  const counts = $('#status-counts'); counts.replaceChildren();
  for (const status of statuses) { const item = element('div', 'status-count'); item.append(element('strong', '', stats.by_reading_status[status]), element('span', '', human(status))); counts.append(item); }
  const distribution = $('#area-distribution'); distribution.replaceChildren();
  for (const area of stats.by_area) {
    const row = element('div', 'area-row'); const head = element('div', 'area-row-head'); const button = element('button', '', area.name); button.type = 'button';
    button.addEventListener('click', () => { $('#filter-area').value = area.id; state.page = 1; loadEntries().catch(showError); $('#library').scrollIntoView({ block: 'start' }); });
    head.append(button, element('span', '', area.count));
    const bar = element('progress'); bar.max = Math.max(stats.total_entries, 1); bar.value = area.count; bar.setAttribute('aria-label', `${area.name}: ${area.count} entries`);
    row.append(head, bar); distribution.append(row);
  }
}
function badge(status) { return element('span', `badge status-${status}`, human(status)); }
function tags(areas) { const node = element('div', 'tags'); for (const area of areas) node.append(element('span', 'tag', area.name)); return node; }
function card(entry) {
  const article = element('article', 'entry-card'); const meta = element('div', 'entry-meta');
  meta.append(badge(entry.reading_status), element('span', '', human(entry.source_type)), element('span', '', entry.publication_year || 'Undated'), element('span', '', `Priority ${entry.priority}/5`));
  const title = element('button', 'entry-title', entry.title); title.type = 'button'; title.addEventListener('click', () => openDetails(entry.id));
  const bottom = element('div', 'card-bottom'); const actions = element('div', 'card-actions');
  const edit = element('button', 'text-button', 'Edit record'); edit.type = 'button'; edit.addEventListener('click', () => openEditor(entry));
  const view = element('button', 'text-button', 'Read details ↗'); view.type = 'button'; view.addEventListener('click', () => openDetails(entry.id)); actions.append(edit, view); bottom.append(tags(entry.areas), actions);
  article.append(meta, title, element('p', 'authors', entry.authors.join(' · ') || 'No authors listed'));
  if (entry.abstract || entry.notes) article.append(element('p', 'excerpt', entry.abstract || entry.notes));
  article.append(bottom); return article;
}
async function loadEntries() {
  const request = ++state.request; const list = $('#entry-list'); list.setAttribute('aria-busy', 'true');
  const parameters = new URLSearchParams();
  for (const [key, value] of new FormData($('#filters'))) if (value !== '') parameters.set(key, value);
  parameters.set('page', state.page);
  try {
    const result = await api(`/api/entries?${parameters}`);
    if (request !== state.request) return;
    if (state.page > Math.max(result.pages, 1)) { state.page = Math.max(result.pages, 1); return await loadEntries(); }
    state.pages = result.pages; list.replaceChildren();
    if (result.items.length) for (const entry of result.items) list.append(card(entry));
    else list.append(element('p', 'empty', 'No entries on this shelf yet.\nAdd research or adjust your filters to find a new connection.'));
    $('#result-count').textContent = `${result.total} ${result.total === 1 ? 'entry' : 'entries'}`;
    $('#page-label').textContent = `Page ${state.page} of ${Math.max(result.pages, 1)}`;
    $('#previous').disabled = state.page <= 1; $('#next').disabled = state.page >= result.pages;
  } catch (error) { if (request === state.request) { list.replaceChildren(element('p', 'empty', 'The library could not be loaded. Check your connection, then search again.')); throw error; } }
  finally { if (request === state.request) list.setAttribute('aria-busy', 'false'); }
}
function showError(error) { notice(errorText(error), true); }
async function refresh(withAreas = false) {
  if (withAreas) { state.areas = await api('/api/areas'); populateAreas(); }
  await Promise.all([loadEntries(), loadStats()]);
}
function openEditor(entry = null) {
  state.editing = entry?.id || null; const form = $('#entry-form'); form.reset();
  $('#form-error').hidden = true; $('#entry-dialog-title').textContent = entry ? 'Edit research' : 'Add research';
  if (entry) {
    for (const field of ['title', 'publication_year', 'doi', 'url', 'source_type', 'abstract', 'notes', 'reading_status', 'priority']) form.elements[field].value = entry[field] ?? '';
    form.elements.authors.value = entry.authors.join('\n');
  }
  const selected = new Set(entry?.areas.map(area => area.id) || []);
  for (const input of form.querySelectorAll('[name=area]')) input.checked = selected.has(Number(input.value));
  $('#entry-dialog').showModal(); form.elements.title.focus();
}
async function saveEntry(event) {
  event.preventDefault(); const form = event.currentTarget; const data = new FormData(form); const values = {};
  for (const key of ['title', 'source_type', 'reading_status']) values[key] = data.get(key);
  for (const key of ['doi', 'url', 'abstract', 'notes']) values[key] = data.get(key).trim() || null;
  values.authors = data.get('authors').split('\n').map(value => value.trim()).filter(Boolean);
  values.publication_year = data.get('publication_year') ? Number(data.get('publication_year')) : null;
  values.priority = Number(data.get('priority')); values.areas = data.getAll('area').map(Number);
  $('#save-entry').disabled = true; $('#form-error').hidden = true;
  try {
    await api(state.editing ? `/api/entries/${state.editing}` : '/api/entries', { method: state.editing ? 'PUT' : 'POST', body: JSON.stringify(values) });
    $('#entry-dialog').close(); notice(state.editing ? 'Research entry updated.' : 'Research added to your shelf.'); await refresh();
  } catch (error) { $('#form-error').textContent = errorText(error); $('#form-error').hidden = false; $('#form-error').scrollIntoView({ block: 'nearest' }); }
  finally { $('#save-entry').disabled = false; }
}
function detailSection(heading, text) { const section = element('section', 'detail-section'); section.append(element('h3', '', heading), element('div', 'detail-body', text || 'Not provided')); return section; }
async function openDetails(id) {
  try {
    const entry = await api(`/api/entries/${id}`); state.selected = entry;
    const content = $('#detail-content'); content.replaceChildren();
    const title = element('h2', 'detail-title', entry.title); title.id = 'detail-title';
    content.append(badge(entry.reading_status), title, element('p', 'authors', entry.authors.join(' · ') || 'No authors listed'), element('p', 'detail-info', `${human(entry.source_type)} · ${entry.publication_year || 'Undated'} · Priority ${entry.priority}/5`), tags(entry.areas));
    const links = element('div', 'detail-links');
    if (entry.doi) { const link = element('a', '', `DOI: ${entry.doi}`); link.href = `https://doi.org/${entry.doi}`; link.target = '_blank'; link.rel = 'noopener noreferrer'; links.append(link); }
    if (entry.url) { const link = element('a', '', entry.url); link.href = entry.url; link.target = '_blank'; link.rel = 'noopener noreferrer'; links.append(link); }
    content.append(links, detailSection('Abstract', entry.abstract), detailSection('Research notes', entry.notes), element('p', 'small muted', `Added ${new Date(entry.created_at).toLocaleString()} · Updated ${new Date(entry.updated_at).toLocaleString()}`));
    $('#detail-dialog').showModal();
  } catch (error) { showError(error); }
}
async function exportLibrary() {
  $('#export-button').disabled = true;
  try {
    const backup = await api('/api/export'); const blob = new Blob([JSON.stringify(backup, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob); const link = element('a'); link.href = url; link.download = `researchshelf-${new Date().toISOString().slice(0, 10)}.json`; document.body.append(link); link.click(); link.remove(); URL.revokeObjectURL(url); notice('Library backup exported.');
  } catch (error) { showError(error); } finally { $('#export-button').disabled = false; }
}
async function importLibrary() {
  const file = $('#import-file').files[0]; const output = $('#import-result');
  if (!file) { output.textContent = 'Choose a JSON backup first.'; return; }
  if (file.size > 25 * 1024 * 1024) { output.textContent = 'Choose a backup no larger than 25 MiB.'; return; }
  $('#import-button').disabled = true; output.textContent = 'Validating and importing…';
  try {
    let backup; try { backup = JSON.parse(await file.text()); } catch { throw new Error('This file is not valid JSON. Nothing was imported.'); }
    const result = await api('/api/import', { method: 'POST', body: JSON.stringify(backup) });
    output.textContent = `${result.imported} imported · ${result.skipped} skipped · ${result.rejected} rejected.\n` + result.skipped_entries.map(entry => `Skipped “${entry.title}”: ${entry.conflicts.map(conflict => `${conflict.matched_fields.join('/')} matches “${conflict.title}”`).join('; ')}`).join('\n');
    await refresh(true); notice('Backup processed. See Backup & restore for the summary.');
  } catch (error) { output.textContent = errorText(error); showError(error); }
  finally { $('#import-button').disabled = false; }
}
for (const source of sources) { addOption($('#filter-source'), source, human(source)); addOption($('#entry-form').elements.source_type, source, human(source)); }
$('#filters').addEventListener('submit', event => { event.preventDefault(); state.page = 1; loadEntries().catch(showError); });
$('#filters').addEventListener('change', event => { if (event.target.id !== 'search') { if (!$('#filters').reportValidity()) return; state.page = 1; loadEntries().catch(showError); } });
$('#clear-filters').addEventListener('click', () => { $('#filters').reset(); state.page = 1; loadEntries().catch(showError); });
$('#previous').addEventListener('click', () => { if (state.page > 1) { state.page--; loadEntries().catch(showError); } });
$('#next').addEventListener('click', () => { if (state.page < state.pages) { state.page++; loadEntries().catch(showError); } });
$('#new-entry').addEventListener('click', () => openEditor());
$('#entry-form').addEventListener('submit', saveEntry);
for (const button of document.querySelectorAll('.close-dialog')) button.addEventListener('click', () => button.closest('dialog').close());
$('#detail-edit').addEventListener('click', () => { $('#detail-dialog').close(); openEditor(state.selected); });
$('#detail-delete').addEventListener('click', () => { state.deleting = state.selected; $('#confirm-message').textContent = `Remove “${state.deleting.title}” from your library?`; $('#confirm-dialog').showModal(); $('#cancel-delete').focus(); });
$('#cancel-delete').addEventListener('click', () => $('#confirm-dialog').close());
$('#confirm-delete').addEventListener('click', async () => {
  $('#confirm-delete').disabled = true;
  try { await api(`/api/entries/${state.deleting.id}`, { method: 'DELETE' }); $('#confirm-dialog').close(); $('#detail-dialog').close(); notice('Research entry deleted.'); await refresh(); }
  catch (error) { $('#confirm-dialog').close(); showError(error); }
  finally { $('#confirm-delete').disabled = false; }
});
$('#export-button').addEventListener('click', exportLibrary); $('#import-button').addEventListener('click', importLibrary);
refresh(true).catch(showError);
