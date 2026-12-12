(() => {
  const slides = [...document.querySelectorAll('.slide')];
  const main = slides.filter((s) => s.dataset.n).length;
  const owner = 'Final Thesis Defense · Dahayu Azhka Daeshawnda · 10231027';

  for (const s of slides) {
    const f = s.querySelector('footer');
    if (!f) continue;
    const page = s.dataset.n ? `${String(s.dataset.n).padStart(2, '0')} / ${main}` : `Backup ${s.dataset.b}`;
    f.innerHTML = `<span>${owner}</span><span>${page}</span>`;
  }

  // Show the "record the demo" banner only when the video file cannot be loaded.
  const video = document.getElementById('demo-video');
  if (video) video.addEventListener('error', () => video.parentElement.classList.add('missing'));

  const params = new URLSearchParams(location.search);
  if (params.has('export')) {
    document.body.classList.add('export');
    if (video) video.removeAttribute('controls');
    return;
  }

  document.body.classList.add('view');
  const counter = document.getElementById('counter');
  let i = Math.max(0, Math.min(slides.length - 1, (parseInt(location.hash.slice(1), 10) || 1) - 1));

  const fit = () => {
    const k = Math.min(innerWidth / 1600, innerHeight / 900);
    for (const s of slides) s.style.transform = `translate(-50%, -50%) scale(${k})`;
  };

  const show = (n) => {
    i = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, j) => s.classList.toggle('active', j === i));
    const s = slides[i];
    counter.textContent = s.dataset.n ? `${s.dataset.n} / ${main}` : s.dataset.b;
    history.replaceState(null, '', `#${i + 1}`);
    if (video) {
      if (s.contains(video) && !video.parentElement.classList.contains('missing')) {
        video.currentTime = 0; video.play().catch(() => {});
      } else video.pause();
    }
  };

  addEventListener('resize', fit);
  addEventListener('keydown', (e) => {
    if (['ArrowRight', 'PageDown', ' ', 'Enter'].includes(e.key)) { e.preventDefault(); show(i + 1); }
    else if (['ArrowLeft', 'PageUp', 'Backspace'].includes(e.key)) { e.preventDefault(); show(i - 1); }
    else if (e.key === 'Home') show(0);
    else if (e.key === 'End') show(main - 1);
    else if (e.key === 'f') document.documentElement.requestFullscreen?.();
  });
  document.getElementById('prev').addEventListener('click', () => show(i - 1));
  document.getElementById('next').addEventListener('click', () => show(i + 1));
  document.getElementById('deck').addEventListener('click', (e) => {
    if (e.target.closest('a, button, video')) return;
    show(e.clientX < innerWidth / 3 ? i - 1 : i + 1);
  });

  fit();
  show(i);
})();
