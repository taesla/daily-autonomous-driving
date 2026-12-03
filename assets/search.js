const search = document.querySelector('.search-menu');
const input = document.querySelector('#site-search');

search?.addEventListener('toggle', () => {
  if (search.open) input.focus();
});

search?.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') {
    search.open = false;
    search.querySelector('summary').focus();
  }
});

const archive = document.querySelector('#archive');
const query = new URLSearchParams(location.search).get('q')?.trim();
if (archive && query) {
  input.value = query;
  const terms = query.toLocaleLowerCase('ko').split(/\s+/);
  let matches = 0;
  for (const group of archive.querySelectorAll('.archive-group')) {
    let groupMatches = 0;
    for (const entry of group.querySelectorAll('.archive-entry')) {
      const searchable = (entry.textContent + ' ' + entry.dataset.keywords).toLocaleLowerCase('ko');
      const match = terms.every((term) => searchable.includes(term));
      entry.hidden = !match;
      if (match) groupMatches += 1;
    }
    group.hidden = groupMatches === 0;
    matches += groupMatches;
  }
  const status = document.querySelector('#search-status');
  status.textContent = `“${query}” 검색 결과 ${matches}건`;
  status.hidden = false;
}
