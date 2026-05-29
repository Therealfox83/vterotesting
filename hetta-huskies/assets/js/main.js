// Hetta Huskies — minimal client behavior
(function () {
  'use strict';

  const header = document.getElementById('siteHeader');
  const navToggle = document.querySelector('.nav-toggle');

  // ---- Mobile menu ----
  // Scroll position when the menu was opened — used to auto-close on scroll
  // without firing on tiny iOS rubber-band jitters.
  let menuOpenScrollY = null;

  const closeMenu = () => {
    if (!header || !header.classList.contains('menu-open')) return;
    header.classList.remove('menu-open');
    if (navToggle) navToggle.setAttribute('aria-expanded', 'false');
    menuOpenScrollY = null;
  };

  if (navToggle) {
    navToggle.addEventListener('click', () => {
      const open = header.classList.toggle('menu-open');
      navToggle.setAttribute('aria-expanded', String(open));
      menuOpenScrollY = open ? window.scrollY : null;
    });
    // Close menu when any header link is tapped (nav links, lang switcher, Book CTA)
    header.querySelectorAll('.primary-nav a, .nav-actions a').forEach(a =>
      a.addEventListener('click', closeMenu)
    );
    // Close on Escape for keyboard users
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') closeMenu();
    });
  }

  // ---- Sticky-header scroll state + auto-collapse mobile menu ----
  const onScroll = () => {
    if (!header) return;
    const y = window.scrollY;
    if (y > 60) header.classList.add('is-scrolled');
    else header.classList.remove('is-scrolled');
    // Auto-close the mobile menu once the user scrolls a meaningful amount
    if (menuOpenScrollY !== null && Math.abs(y - menuOpenScrollY) > 8) {
      closeMenu();
    }
  };
  onScroll();
  window.addEventListener('scroll', onScroll, { passive: true });

  // ---- Tour filter ----
  const pills = document.querySelectorAll('.filter-pills .pill');
  const cards = document.querySelectorAll('#toursGrid .tour-card');

  pills.forEach(pill => {
    pill.addEventListener('click', () => {
      const filter = pill.dataset.filter;

      pills.forEach(p => {
        const active = p === pill;
        p.classList.toggle('is-active', active);
        p.setAttribute('aria-selected', String(active));
      });

      cards.forEach(card => {
        const cats = (card.dataset.cat || '').split(' ');
        const show = filter === 'all' || cats.includes(filter);
        card.classList.toggle('is-hidden', !show);
      });
    });
  });

  // ---- Newsletter signup (real: validates + opens mailto) ----
  const newsForm = document.getElementById('newsForm');
  if (newsForm) {
    const newsSuccess = document.getElementById('newsSuccess');
    newsForm.addEventListener('submit', e => {
      e.preventDefault();
      const input = newsForm.querySelector('input[type=email]');
      const email = (input.value || '').trim();
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        input.focus();
        input.setAttribute('aria-invalid', 'true');
        input.style.borderColor = '#E8A055';
        return;
      }
      input.removeAttribute('aria-invalid');
      const subject = encodeURIComponent('Newsletter signup — Hetta Huskies');
      const body = encodeURIComponent(
        `Hi Hetta Huskies team,\n\nPlease add me to your newsletter.\n\nEmail: ${email}\n\nThank you!`
      );
      window.location.href = `mailto:info@hettahuskies.com?subject=${subject}&body=${body}`;
      if (newsSuccess) newsSuccess.hidden = false;
      const btn = newsForm.querySelector('button');
      if (btn) { btn.textContent = 'Welcome ✓'; btn.disabled = true; }
    });
  }

  // ---- Live blog feed from medium.com/hetta-huskies (via rss2json) ----
  const blogGrid = document.getElementById('blogGrid');
  if (blogGrid) {
    const FEED = 'https://medium.com/feed/hetta-huskies';
    const FALLBACK_LINK = 'https://medium.com/hetta-huskies';
    const url = 'https://api.rss2json.com/v1/api.json?rss_url=' + encodeURIComponent(FEED);

    // DOMParser parses HTML inertly — no script execution, no image loads.
    // Setting .innerHTML on a detached <div> does trigger <img onerror>,
    // which is an XSS sink if the feed is ever poisoned. DOMParser isn't.
    const stripHtml = (html) => {
      try {
        const doc = new DOMParser().parseFromString(html || '', 'text/html');
        return (doc.body.textContent || '').replace(/\s+/g, ' ').trim();
      } catch (_) { return ''; }
    };
    const fmtDate = (s) => {
      try {
        // Try a direct parse first (handles values that already carry a TZ
        // offset, e.g. "...+02:00"); only normalise the space->T + 'Z' shape
        // for the bare "YYYY-MM-DD HH:MM:SS" form rss2json sometimes returns.
        let d = new Date(String(s || ''));
        if (isNaN(d)) d = new Date(String(s || '').replace(' ', 'T') + 'Z');
        return isNaN(d) ? '' : d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
      } catch { return ''; }
    };
    const firstImg = (html) => {
      const m = (html || '').match(/<img[^>]+src=["']([^"']+)["']/i);
      return m ? m[1] : '';
    };
    // Allow only http(s) URLs through hrefs / src — drops javascript:, data:, etc.
    const safeUrl = (s, fallback) => {
      try {
        const u = new URL(String(s || ''), location.href);
        if (u.protocol === 'http:' || u.protocol === 'https:') return u.href;
      } catch (_) {}
      return fallback;
    };
    const escAttr = (s) => String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/"/g, '&quot;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
    const escText = escAttr;

    // 8-second timeout — rss2json sometimes hangs; we don't want the spinner forever.
    const fetchWithTimeout = (url, ms) => {
      const ctrl = new AbortController();
      const t = setTimeout(() => ctrl.abort(), ms);
      return fetch(url, { cache: 'no-store', signal: ctrl.signal })
        .finally(() => clearTimeout(t));
    };

    const renderFallback = () => {
      blogGrid.innerHTML = `
        <div class="blog-fallback">
          <p>Recent writing lives on <a href="${FALLBACK_LINK}" target="_blank" rel="noopener noreferrer">medium.com/hetta-huskies</a> — sled-dog welfare, expedition planning, life at 68°N.</p>
        </div>
      `;
      blogGrid.setAttribute('aria-busy', 'false');
    };

    fetchWithTimeout(url, 8000)
      .then(r => { if (!r.ok) throw new Error('fetch ' + r.status); return r.json(); })
      .then(data => {
        if (!data || data.status !== 'ok' || !Array.isArray(data.items) || !data.items.length) {
          throw new Error('feed not ok');
        }
        const items = data.items.slice(0, 3);
        blogGrid.innerHTML = items.map(it => {
          const title = escText(stripHtml(it.title).slice(0, 120));
          const link = safeUrl(it.link, FALLBACK_LINK);
          const date = escText(fmtDate(it.pubDate));
          const fullPrev = stripHtml(it.description || it.content || '');
          const preview = escText(fullPrev.slice(0, 160));
          const ellipsis = preview && fullPrev.length > 160 ? '…' : '';
          const rawImg = it.thumbnail && it.thumbnail !== '' ? it.thumbnail : firstImg(it.content || it.description);
          const img = rawImg ? safeUrl(rawImg, '') : '';
          return `
            <article class="blog-card">
              ${img ? `<a class="blog-card-img" href="${escAttr(link)}" target="_blank" rel="noopener noreferrer"><img src="${escAttr(img)}" alt="" loading="lazy" referrerpolicy="no-referrer" /></a>` : ''}
              <div class="blog-card-body">
                <p class="blog-date">${date}</p>
                <h3 class="blog-title"><a href="${escAttr(link)}" target="_blank" rel="noopener noreferrer">${title}</a></h3>
                <p class="blog-excerpt">${preview}${ellipsis}</p>
                <a href="${escAttr(link)}" target="_blank" rel="noopener noreferrer" class="blog-readmore">Read on Medium <span aria-hidden="true">→</span></a>
              </div>
            </article>
          `;
        }).join('');
        blogGrid.setAttribute('aria-busy', 'false');
      })
      .catch(renderFallback);
  }

  // ---- Booking form stub ----
  const form = document.getElementById('bookForm');
  if (form) {
    form.addEventListener('submit', e => {
      e.preventDefault();
      const tour = (form.querySelector('select[name="tour"]') || {}).value || '';
      const month = (form.querySelector('select[name="month"]') || {}).value || '';
      const emailInput = form.querySelector('input[type="email"]');
      const email = ((emailInput && emailInput.value) || '').trim();

      // Basic validation
      if (!tour || !month || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        [form.querySelector('select[name="tour"]'),
         form.querySelector('select[name="month"]'),
         emailInput].forEach(el => {
          if (!el) return;
          const bad = (el.value || '').trim() === '' ||
                      (el === emailInput && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email));
          if (bad) {
            el.setAttribute('aria-invalid', 'true');
            el.style.borderColor = '#E8A055';
          } else {
            el.removeAttribute('aria-invalid');
            el.style.borderColor = '';
          }
        });
        return;
      }

      const subject = encodeURIComponent(`Booking enquiry — ${tour}`);
      const body = encodeURIComponent(
        `Hi Hetta Huskies team,\n\n` +
        `I'd like to enquire about a tour.\n\n` +
        `Tour:  ${tour}\n` +
        `Month: ${month}\n` +
        `Email: ${email}\n\n` +
        `Please come back to me with available dates.\n\n` +
        `Thank you!`
      );
      window.location.href = `mailto:info@hettahuskies.com?subject=${subject}&body=${body}`;

      const success = form.querySelector('.book-success');
      const btn = form.querySelector('button[type="submit"]');
      if (success) success.hidden = false;
      if (btn) {
        btn.textContent = 'Sent ✓';
        btn.disabled = true;
      }
    });
  }

  // ---- Hero carousel ----
  const carousel = document.getElementById('heroCarousel');
  if (carousel) {
    const slides = Array.from(carousel.querySelectorAll('.hero-slide'));
    const dots = Array.from(document.querySelectorAll('.hero-dot'));
    const total = slides.length;
    const INTERVAL = 6000;
    let current = 0;
    let timer = null;
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    const show = (i) => {
      current = (i + total) % total;
      slides.forEach((s, k) => {
        if (k === current) {
          // restart the Ken Burns zoom cleanly each time the slide re-shows
          s.classList.remove('is-active');
          void s.offsetWidth;
          s.classList.add('is-active');
        } else {
          s.classList.remove('is-active');
        }
      });
      dots.forEach((d, k) => {
        d.classList.remove('is-active');
        // force reflow so the progress animation restarts cleanly
        if (k === current) { void d.offsetWidth; d.classList.add('is-active'); }
      });
    };
    const next = () => show(current + 1);
    const start = () => {
      if (reducedMotion || timer) return;
      timer = setInterval(next, INTERVAL);
    };
    const stop = () => { if (timer) { clearInterval(timer); timer = null; } };

    dots.forEach(d => d.addEventListener('click', () => {
      const idx = parseInt(d.dataset.slide, 10);
      stop(); show(idx); start();
    }));

    // Pause when the tab is hidden — saves battery, avoids stacked transitions
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stop(); else start();
    });

    start();
  }

  // ---- Live weather/snow (Open-Meteo, free, no key) ----
  (async function loadWeather() {
    const pill = document.getElementById('weatherPill');
    const liveTempEls = document.querySelectorAll('.js-live-temp');
    const liveSnowEls = document.querySelectorAll('.js-live-snow');
    const liveStampEls = document.querySelectorAll('.js-live-stamp');
    if (!pill && !liveTempEls.length && !liveSnowEls.length) return;

    const CACHE_KEY = 'hh_weather_v1';
    const TTL_MS = 15 * 60 * 1000;
    const valueEl = pill && pill.querySelector('.weather-value');
    const iconEl = pill && pill.querySelector('.weather-icon');

    const render = (c) => {
      const tempC = Math.round(c.temperature_2m);
      const snowCm = Math.round((c.snow_depth || 0) * 100);
      const stamp = new Date().toLocaleTimeString([], {hour:'2-digit', minute:'2-digit'});

      // Header pill — always lead with the snowflake.
      if (pill) {
        if (iconEl) iconEl.textContent = '❄';
        if (valueEl) valueEl.textContent = snowCm + ' cm · ' + tempC + '°C';
        pill.classList.add('is-loaded');
        pill.setAttribute('title', 'Live from Hetta · updated ' + stamp);
      }

      // Visit-section detail values.
      liveTempEls.forEach(el => { el.textContent = tempC + '°C'; el.classList.add('is-loaded'); });
      liveSnowEls.forEach(el => { el.textContent = snowCm + ' cm'; el.classList.add('is-loaded'); });
      liveStampEls.forEach(el => { el.textContent = stamp; });
    };

    try {
      const cached = sessionStorage.getItem(CACHE_KEY);
      if (cached) {
        const { data, ts } = JSON.parse(cached);
        if (Date.now() - ts < TTL_MS && data && Number.isFinite(data.temperature_2m)) { render(data); return; }
      }
    } catch (_) {}

    try {
      const ctrl = new AbortController();
      const to = setTimeout(() => ctrl.abort(), 6000);
      const r = await fetch(
        'https://api.open-meteo.com/v1/forecast?latitude=68.385&longitude=23.899&current=temperature_2m,snow_depth,weather_code&timezone=Europe/Helsinki',
        { signal: ctrl.signal }
      ).finally(() => clearTimeout(to));
      if (!r.ok) throw new Error('http ' + r.status);
      const j = await r.json();
      if (!j || !j.current || !Number.isFinite(j.current.temperature_2m)) throw new Error('shape');
      try { sessionStorage.setItem(CACHE_KEY, JSON.stringify({ data: j.current, ts: Date.now() })); } catch (_) {}
      render(j.current);
    } catch (_) {
      if (pill) pill.hidden = true;
      liveTempEls.forEach(el => el.textContent = '—');
      liveSnowEls.forEach(el => el.textContent = '—');
    }
  })();

  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- "Did you know?" flip cards (disclosure: click / Enter / Space) ----
  // .is-flipped is the single source of truth; aria-expanded + back aria-hidden
  // stay in sync so the announced state always matches what's shown.
  document.querySelectorAll('.fact-card').forEach(card => {
    const back = card.querySelector('.fact-back');
    card.addEventListener('click', () => {
      const open = card.classList.toggle('is-flipped');
      card.setAttribute('aria-expanded', String(open));
      if (back) back.setAttribute('aria-hidden', String(!open));
    });
  });

  // ---- IntersectionObserver fade-ins (with staggered cascade) ----
  if (!reduced && 'IntersectionObserver' in window) {
    const targets = Array.from(document.querySelectorAll(
      '.section-head, .pillar, .tour-card, .moment, .dog-card, .stay-card, .ta-panel, ' +
      '.info-block, .visit-map, .book-panel, .facts-grid li, .award-card, .more-card, .adopt-card'
    ));
    targets.forEach(el => el.classList.add('reveal'));

    // Stagger siblings that share a parent so rows flow in one-by-one
    const groups = new Map();
    targets.forEach(el => {
      const arr = groups.get(el.parentElement) || [];
      arr.push(el);
      groups.set(el.parentElement, arr);
    });
    groups.forEach(arr => arr.forEach((el, i) => {
      el.style.setProperty('--rd', Math.min(i, 6) * 70 + 'ms');
    }));

    const io = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: '0px 0px -10% 0px', threshold: 0.08 });

    targets.forEach(el => io.observe(el));
  }

  // ---- Count-up numbers (stats + breed %s + fact figures) ----
  const countEls = document.querySelectorAll('[data-count-to]');
  if (countEls.length && 'IntersectionObserver' in window && !reduced) {
    const fmt = (n, sep) => sep ? Math.round(n).toLocaleString('en-US') : String(Math.round(n));
    const run = el => {
      if (el.dataset.counted) return;   // guard against re-running
      el.dataset.counted = '1';
      const to = parseFloat(el.dataset.countTo) || 0;
      const pre = el.dataset.countPrefix || '';
      const suf = el.dataset.countSuffix || '';
      const sep = el.dataset.countSep === '1';
      const dur = 1100;
      let start = null;
      const step = ts => {
        if (start === null) start = ts;
        const p = Math.min((ts - start) / dur, 1);
        const eased = 1 - Math.pow(1 - p, 3);
        el.textContent = pre + fmt(to * eased, sep) + suf;
        if (p < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    };
    const cio = new IntersectionObserver(entries => {
      entries.forEach(e => {
        if (e.isIntersecting) { run(e.target); cio.unobserve(e.target); }
      });
    }, { threshold: 0.6 });
    countEls.forEach(el => cio.observe(el));
  }

  // ---- Gentle parallax on the "day on the trail" moment images ----
  // Bind unconditionally; gate the per-frame work with live media queries so it
  // turns on/off as the viewport crosses 768px or reduced-motion changes.
  const pimgs = Array.from(document.querySelectorAll('.moment-img img'));
  if (pimgs.length) {
    const wideMql = window.matchMedia('(min-width: 768px)');
    const motionMql = window.matchMedia('(prefers-reduced-motion: reduce)');
    let ticking = false;
    const update = () => {
      ticking = false;
      const on = wideMql.matches && !motionMql.matches;
      if (!on) { pimgs.forEach(img => { img.style.transform = ''; img.style.willChange = ''; }); return; }
      const vh = window.innerHeight;
      // READ phase first (all rects), then WRITE phase — avoids per-image layout thrash.
      const rects = pimgs.map(img => img.getBoundingClientRect());
      pimgs.forEach((img, i) => {
        const r = rects[i];
        if (r.bottom < 0 || r.top > vh) { img.style.willChange = ''; return; }
        img.style.willChange = 'transform';   // promote only while visible
        const frac = ((r.top + r.height / 2) - vh / 2) / (vh / 2); // -1..1
        const shift = Math.max(-10, Math.min(10, -frac * 10));
        img.style.transform = 'scale(1.08) translateY(' + shift.toFixed(1) + 'px)';
      });
    };
    const onScroll = () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    wideMql.addEventListener('change', update);
    motionMql.addEventListener('change', update);
    update();
  }
})();
