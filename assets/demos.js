/* Local sample data only. Controls stay hidden until their handlers are ready. */
(function () {
  'use strict';

  const demo = document.querySelector('#demo');
  const range = demo.querySelector('input');
  const output = demo.querySelector('output');
  const count = demo.querySelector('#above');
  const peak = demo.querySelector('strong');
  const apply = demo.querySelector('button');
  const label = apply.querySelector('span');
  const removeLabel = label.textContent;
  const limit = demo.querySelector('.threshold');
  const line = demo.querySelector('.trace.pulse');
  const area = demo.querySelector('.area.pulse');
  const dots = Array.from(demo.querySelectorAll('[data-bpm]'));
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');

  // Three suspect readings between two ordinary samples. The rest of the ride peaks at 160.
  const readings = dots.map(dot => Number(dot.dataset.bpm));
  const original = [139.1, ...dots.map(dot => dot.cy.baseVal.value), 141];
  let current = original;
  let frame;

  function redraw(target) {
    cancelAnimationFrame(frame);
    const start = performance.now();
    const from = current;
    function draw(now) {
      const t = reduced.matches ? 1 : Math.min(1, Math.max(0, (now - start) / 420));
      const progress = (1 - Math.cos(t * Math.PI)) / 2;
      current = target.map((y, i) => from[i] + progress * (y - from[i]));
      const path = 'M272.9,139.1L' + dots.map((dot, i) =>
        dot.cx.baseVal.value + ',' + current[i + 1]
      ).join(' ') + ' 299.3,141';
      line.setAttribute('d', path);
      area.setAttribute('d', path + 'L299.3,256H272.9Z');
      if (t < 1) frame = requestAnimationFrame(draw);
    }
    draw(start);
  }

  // Bridge only the samples above the chosen threshold. Keep every other sample in place.
  function editedSeries(threshold) {
    const values = original.slice();
    let left = 0;
    for (let right = 1; right < values.length; right++) {
      if (right < values.length - 1 && readings[right - 1] > threshold) continue;
      for (let i = left + 1; i < right; i++) {
        const fraction = (i - left) / (right - left);
        values[i] = values[left] + fraction * (values[right] - values[left]);
      }
      left = right;
    }
    return values;
  }

  function updateThreshold() {
    const threshold = range.valueAsNumber;
    const selected = readings.filter(value => value > threshold).length;
    const bpm = threshold + ' bpm';
    range.setAttribute('aria-valuetext', bpm);
    output.value = bpm;
    const description = range.disabled ? count.dataset.removed : count.dataset.label;
    count.textContent = description + ' · ' + selected;
    limit.querySelector('text').textContent = bpm;
    // The chart spans 250 bpm over 200 SVG units. Its starting threshold is 185.
    limit.setAttribute('transform', 'translate(0 ' + (185 - threshold) * 0.8 + ')');
    dots.forEach((dot, i) => dot.style.opacity = readings[i] > threshold ? '1' : '0');
    apply.disabled = selected === 0;
    demo.classList.toggle('empty', selected === 0);
  }

  range.addEventListener('input', updateThreshold);
  apply.addEventListener('click', () => {
    const edited = demo.classList.toggle('edited');
    const threshold = range.valueAsNumber;
    range.disabled = edited;
    updateThreshold();
    label.textContent = edited ? apply.dataset.undo : removeLabel;
    peak.textContent = Math.max(160, ...readings.filter(v => !edited || v <= threshold)) + ' bpm';
    redraw(edited ? editedSeries(threshold) : original);
    if (!reduced.matches) {
      peak.animate([{ opacity: 0.4, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], 280);
    }
  });
  updateThreshold();
  apply.hidden = false;
  demo.querySelector('.slider').hidden = false;
  document.querySelector('.try-spikes').hidden = false;

  document.querySelectorAll('.sample').forEach(sample => {
    const card = sample.closest('.lp-card');
    const button = sample.querySelector('button');
    const status = sample.querySelector('[role="status"]');
    const action = button.textContent;
    const before = status.textContent;
    button.addEventListener('click', () => {
      // A quick tap can arrive before the first chart entrance has finished.
      card.classList.add('started');
      const edited = card.classList.toggle('edited');
      button.textContent = edited ? button.dataset.undo : action;
      status.textContent = edited ? status.dataset.result : before;
    });
    sample.hidden = false;
  });
})();
