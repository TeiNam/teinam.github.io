(function () {
  var root = document.documentElement;
  var btn = document.getElementById('theme-toggle');
  function label() { if (btn) btn.textContent = root.dataset.theme === 'dark' ? 'light mode' : 'dark mode'; }
  label();
  function currentTheme() { return root.dataset.theme === 'dark' ? 'dark' : 'light'; }

  if (btn) btn.addEventListener('click', function () {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    localStorage.setItem('theme', root.dataset.theme);
    label();
    // giscus 는 iframe 안에 있어 CSS 가 닿지 않는다. postMessage 로 테마를 따로 알려야
    // 다크 모드에서 흰 댓글창이 남지 않는다.
    var frame = document.querySelector('iframe.giscus-frame');
    if (frame && frame.contentWindow) {
      frame.contentWindow.postMessage(
        { giscus: { setConfig: { theme: currentTheme() } } }, 'https://giscus.app');
    }
  });

  // 댓글 스크립트는 JS 에서 주입한다. data-theme 를 빌드 시점에 박으면 다크 모드로
  // 들어온 사람에게 흰 위젯이 한 번 번쩍인다.
  var gis = document.querySelector('[data-giscus]');
  if (gis) {
    var s = document.createElement('script');
    s.src = 'https://giscus.app/client.js';
    s.async = true;
    s.crossOrigin = 'anonymous';
    var conf = {
      'repo': gis.dataset.repo,
      'repo-id': gis.dataset.repoId,
      'category': gis.dataset.category,
      'category-id': gis.dataset.categoryId,
      'mapping': 'pathname',
      'strict': '1',
      'reactions-enabled': '1',
      'emit-metadata': '0',
      'input-position': 'top',
      'theme': currentTheme(),
      'lang': 'ko',
      'loading': 'lazy'
    };
    Object.keys(conf).forEach(function (k) { s.setAttribute('data-' + k, conf[k]); });
    gis.appendChild(s);
  }

  // 목차 자동 생성 + 현재 위치 하이라이트
  var rail = document.querySelector('[data-toc] .toc');
  var heads = Array.prototype.slice.call(document.querySelectorAll('.prose h2, .prose h3'));
  if (rail && heads.length) {
    heads.forEach(function (h, i) {
      if (!h.id) h.id = 'h-' + i + '-' + (h.textContent || '').trim().toLowerCase().replace(/[^\w가-힣]+/g, '-').slice(0, 40);
      var a = document.createElement('a');
      a.href = '#' + h.id;
      a.textContent = h.textContent;
      a.className = h.tagName === 'H3' ? 'lvl3' : 'lvl2';
      rail.appendChild(a);
    });
    var links = rail.querySelectorAll('a');
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        links.forEach(function (l) { l.classList.toggle('is-active', l.hash === '#' + e.target.id); });
      });
    }, { rootMargin: '-10% 0px -80% 0px' });
    heads.forEach(function (h) { obs.observe(h); });
  }

  // 읽기 진행 표시
  var bar = document.querySelector('.reading-progress i');
  if (bar) window.addEventListener('scroll', function () {
    var max = document.body.scrollHeight - innerHeight;
    bar.style.width = (max > 0 ? (scrollY / max) * 100 : 0) + '%';
  }, { passive: true });

  // 표는 본문보다 넓게 쓰므로, 좁은 화면에서 넘칠 때 가로 스크롤 컨테이너로 감싼다
  document.querySelectorAll('.prose table').forEach(function (t) {
    if (t.parentElement.classList.contains('table-scroll')) return;
    var w = document.createElement('div');
    w.className = 'table-scroll';
    t.parentNode.insertBefore(w, t);
    w.appendChild(t);
  });

  // 코드 복사. rouge 는 div.highlight > pre.highlight > code 로 세 겹을 만든다.
  // 선택자가 바깥 div 와 안쪽 pre 를 둘 다 잡는데, 중복 가드는 자손만 보므로 안쪽 pre 는
  // 부모에 붙은 버튼을 못 보고 하나 더 만든다. 그래서 가장 바깥 블록만 남긴다.
  var codeBlocks = Array.prototype.slice.call(
    document.querySelectorAll('.prose div.highlight, .prose pre'));
  codeBlocks.filter(function (b) {
    return !codeBlocks.some(function (other) { return other !== b && other.contains(b); });
  }).forEach(function (block) {
    var b = document.createElement('button');
    b.className = 'copy-code'; b.type = 'button'; b.textContent = 'copy';
    b.addEventListener('click', function () {
      // 버튼이 블록 안에 있어서 컨테이너의 innerText 를 쓰면 'copy' 가 같이 복사된다.
      var src = block.querySelector('code') || block.querySelector('pre') || block;
      navigator.clipboard.writeText(src.innerText);
      b.textContent = 'copied'; setTimeout(function () { b.textContent = 'copy'; }, 1400);
    });
    block.appendChild(b);
  });

  var cl = document.querySelector('.copy-link');
  if (cl) cl.addEventListener('click', function () {
    navigator.clipboard.writeText(cl.dataset.url);
    cl.textContent = 'copied'; setTimeout(function () { cl.textContent = 'copy link'; }, 1400);
  });

  // 아카이브 필터 + 피드 페이지네이션. 필터로 거른 뒤에 자른다(서버에서 나누면 필터가 한 페이지 안에서만 돈다)
  var filters = document.querySelector('[data-filters]');
  var pager = document.querySelector('[data-pager]');
  var featuredGrid = document.querySelector('[data-featured-grid]');
  var PAGE_SIZE = pager ? parseInt(pager.dataset.pageSize, 10) || 10 : 0;
  var activeFilter = 'all';
  var currentPage = Math.max(1, parseInt(new URLSearchParams(location.search).get('page'), 10) || 1);
  function applyList() {
    var cards = Array.prototype.slice.call(document.querySelectorAll('[data-cards] .post-card'));
    // 큰 카드에 이미 나온 글은 all 에서 목록에 다시 싣지 않는다
    var matched = cards.filter(function (c) {
      if (activeFilter === 'all') return !(featuredGrid && c.hasAttribute('data-featured'));
      return c.dataset.category === activeFilter;
    });
    var pages = pager ? Math.max(1, Math.ceil(matched.length / PAGE_SIZE)) : 1;
    currentPage = Math.min(currentPage, pages);
    if (featuredGrid) featuredGrid.style.display = (activeFilter === 'all' && currentPage === 1) ? '' : 'none';
    cards.forEach(function (c) { c.style.display = 'none'; });
    matched.forEach(function (c, i) {
      if (!pager || Math.floor(i / PAGE_SIZE) === currentPage - 1) c.style.display = '';
    });
    // 피드 목록: 글이 하나도 안 남은 날짜 묶음은 머리글째 숨긴다
    document.querySelectorAll('[data-feed-day]').forEach(function (day) {
      var hasVisible = Array.prototype.some.call(day.querySelectorAll('.post-card'), function (c) { return c.style.display !== 'none'; });
      day.style.display = hasVisible ? '' : 'none';
    });
    if (pager) { renderPager(pages); syncPageUrl(); }
  }
  function syncPageUrl() {
    var url = new URL(location.href);
    if (currentPage > 1) url.searchParams.set('page', currentPage); else url.searchParams.delete('page');
    history.replaceState(null, '', url);
  }
  function renderPager(pages) {
    pager.hidden = pages <= 1;
    pager.innerHTML = '';
    function add(label, target, isActive, isDisabled) {
      var b = document.createElement('button');
      b.type = 'button'; b.textContent = label; b.dataset.page = target;
      if (isActive) { b.classList.add('is-active'); b.setAttribute('aria-current', 'page'); }
      b.disabled = isDisabled;
      pager.appendChild(b);
    }
    add('←', currentPage - 1, false, currentPage === 1);
    for (var n = 1; n <= pages; n++) add(String(n), n, n === currentPage, false);
    add('→', currentPage + 1, false, currentPage === pages);
  }
  if (filters) filters.addEventListener('click', function (e) {
    var b = e.target.closest('button'); if (!b) return;
    filters.querySelectorAll('button').forEach(function (x) { x.classList.toggle('is-active', x === b); });
    activeFilter = b.dataset.filter;
    currentPage = 1;
    applyList();
  });
  if (pager) {
    pager.addEventListener('click', function (e) {
      var b = e.target.closest('button'); if (!b || b.disabled) return;
      currentPage = parseInt(b.dataset.page, 10);
      applyList();
      (featuredGrid && featuredGrid.style.display !== 'none' ? featuredGrid : document.querySelector('[data-cards]')).scrollIntoView({ block: 'start' });
    });
    applyList();
  }
  // 헤더 검색 — 글이 적어 색인 라이브러리 없이 부분 문자열 매칭으로 충분하다
  // ponytail: 글이 수백 편이 되면 그때 lunr 같은 색인으로 교체
  var searchBox = document.querySelector('[data-search]');
  if (searchBox) {
    var SEARCH_LIMIT = 8;
    var input = searchBox.querySelector('input');
    var panel = searchBox.querySelector('.search-results');
    var docs = null;
    var pending = null;

    function setOpen(isOpen) {
      panel.hidden = !isOpen;
      input.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
    }

    function showNote(text) {
      panel.textContent = '';
      var d = document.createElement('div');
      d.className = 'search-note';
      d.textContent = text;
      panel.appendChild(d);
      setOpen(true);
    }

    function loadIndex() {
      if (docs) return Promise.resolve(docs);
      if (!pending) {
        pending = fetch(searchBox.dataset.search)
          .then(function (r) {
            if (!r.ok) throw new Error('HTTP ' + r.status);
            return r.json();
          })
          .then(function (json) { docs = json; return docs; })
          .catch(function (err) {
            pending = null;
            console.error('검색 색인 로드 실패:', err);
            throw err;
          });
      }
      return pending;
    }

    // 제목·본문 요약·태그를 textContent 로만 넣는다. 색인 값을 innerHTML 로 쓰면 XSS 경로가 열린다
    function render(list) {
      if (!list.length) { showNote('결과 없음'); return; }
      panel.textContent = '';
      list.forEach(function (d) {
        var a = document.createElement('a');
        a.href = d.url;
        a.setAttribute('role', 'option');
        var title = document.createElement('span');
        title.className = 'r-title';
        title.textContent = d.title;
        var meta = document.createElement('span');
        meta.className = 'r-meta';
        meta.textContent = [d.date, d.category].filter(Boolean).join(' · ');
        a.appendChild(title);
        a.appendChild(meta);
        panel.appendChild(a);
      });
      setOpen(true);
    }

    // 한국어에는 단어 경계가 없어 부분 문자열로 훑어야 한다. 그래서 docs 본문까지 색인하면
    // 짧은 영문 질의가 다른 낱말 안에서 걸린다(ARIA → VARIABLE). 필터는 그대로 두고,
    // 제목·설명에서 맞은 것을 본문에서만 맞은 것보다 위로 올려 노이즈를 눌러 둔다.
    function scoreOf(d, q) {
      if ((d.title || '').toLowerCase().indexOf(q) !== -1) return 0;
      if ((d.tags || '').toLowerCase().indexOf(q) !== -1) return 1;
      if ((d.category || '').toLowerCase().indexOf(q) !== -1) return 2;
      if ((d.excerpt || '').toLowerCase().indexOf(q) !== -1) return 3;
      return 4;
    }

    function runSearch() {
      var q = input.value.trim().toLowerCase();
      if (!q) { setOpen(false); return; }
      loadIndex().then(function (all) {
        var hits = all.filter(function (d) { return scoreOf(d, q) < 4; });
        hits.sort(function (a, b) { return scoreOf(a, q) - scoreOf(b, q); });
        render(hits.slice(0, SEARCH_LIMIT));
      }).catch(function () {
        showNote('검색을 불러오지 못했습니다');
      });
    }

    input.addEventListener('input', runSearch);
    input.addEventListener('focus', runSearch);
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { input.value = ''; setOpen(false); input.blur(); }
    });
    document.addEventListener('click', function (e) {
      if (!searchBox.contains(e.target)) setOpen(false);
    });
    document.addEventListener('keydown', function (e) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        input.focus();
        input.select();
      }
    });
  }
})();
