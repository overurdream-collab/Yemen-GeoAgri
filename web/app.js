'use strict';
const pick = (id) => document.getElementById(id);
const status = pick('status');
const list = pick('observations');
const studyButton = pick('study').querySelector('button');
let activeAnalysis = null;
function invalidateAnalysis() {
  const wasRunning = activeAnalysis !== null;
  const hadResults = list.childElementCount > 0;
  if (wasRunning) {
    const controller = activeAnalysis;
    activeAnalysis = null;
    controller.abort();
  }
  studyButton.disabled = false;
  list.replaceChildren();
  status.textContent = wasRunning || hadResults
    ? 'تغيّر طلب التحليل. أعد التحليل لعرض نتائج الاختيار الحالي.'
    : '';
}
for (const id of ['start', 'end', 'consent']) {
  pick(id).addEventListener('input', invalidateAnalysis);
  pick(id).addEventListener('change', () => {
    // Date pickers and accessibility actions can emit change without input.
    if (activeAnalysis || list.childElementCount) invalidateAnalysis();
  });
}
pick('mode').addEventListener('change', () => {
  invalidateAnalysis();
  pick('consent').checked = false;
  const fieldMode = pick('mode').value === 'field';
  pick('fieldbox').hidden = !fieldMode;
  if (fieldMode) pick('broadbalk-example').open = false;
});
// The file stays in browser memory until an explicitly consented analysis.
let previewRevision = 0;
let fieldDraft = null;
// Catch obvious crossing edges locally; GEOS remains authoritative for topology.
function ringHasCrossing(ring) {
  const orientation = (a, b, c) =>
    Math.sign((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
  const edgeCount = ring.length - 1;
  for (let i = 0; i < edgeCount; i++) {
    for (let j = i + 2; j < edgeCount; j++) {
      if (i === 0 && j === edgeCount - 1) continue;
      const a = ring[i], b = ring[i + 1], c = ring[j], d = ring[j + 1];
      if (orientation(a, b, c) * orientation(a, b, d) < 0 &&
          orientation(c, d, a) * orientation(c, d, b) < 0) return true;
    }
  }
  return false;
}

function fieldOutline(raw) {
  if (raw && Object.hasOwn(raw, 'crs')) throw new Error('legacy-crs');
  const geometry = raw?.type === 'Feature' ? raw.geometry : raw;
  if (geometry?.type !== 'Polygon' && geometry?.type !== 'MultiPolygon') throw new Error();
  if (Object.hasOwn(geometry, 'crs')) throw new Error('legacy-crs');
  const polygons = geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates;
  if (!Array.isArray(polygons) || !polygons.length) throw new Error();
  let west = Infinity, south = Infinity, east = -Infinity, north = -Infinity;
  const rings = [];
  for (const polygon of polygons) {
    if (!Array.isArray(polygon) || !polygon.length) throw new Error();
    for (const ring of polygon) {
      if (!Array.isArray(ring) || ring.length < 4) throw new Error();
      for (const p of ring) {
        if (!Array.isArray(p) || p.length !== 2 || !p.every(Number.isFinite) ||
            p[0] < 42 || p[0] > 55 || p[1] < 11 || p[1] > 20) throw new Error();
        west = Math.min(west, p[0]); east = Math.max(east, p[0]);
        south = Math.min(south, p[1]); north = Math.max(north, p[1]);
      }
      const last = ring[ring.length - 1];
      if (ring[0][0] !== last[0] || ring[0][1] !== last[1]) throw new Error();
      if (ringHasCrossing(ring)) throw new Error('crossing-ring');
      rings.push(ring);
    }
  }
  const width = east - west, height = north - south;
  if (!(width > 0 && height > 0 && width <= .15 && height <= .15)) throw new Error();
  const lonFactor = Math.cos((north + south) * Math.PI / 360);
  const scale = Math.min(296 / (width * lonFactor), 144 / height);
  const project = ([lon, lat]) => [
    (160 + (lon - (east + west) / 2) * lonFactor * scale).toFixed(2),
    (84 + ((north + south) / 2 - lat) * scale).toFixed(2),
  ].join(' ');
  // Only numeric coordinates enter the SVG path; never render file-provided text.
  return {geometry: {type: geometry.type, coordinates: geometry.coordinates},
    path: rings.map(ring => 'M' + ring.map(project).join(' L') + ' Z').join(' ')};
}

pick('file').addEventListener('change', async () => {
  invalidateAnalysis();
  const revision = ++previewRevision;
  const file = pick('file').files[0];
  const message = pick('boundary-status');
  fieldDraft = null;
  pick('consent').checked = false;
  pick('consent').disabled = true;
  pick('boundary-preview').hidden = true;
  pick('boundary-path').removeAttribute('d');
  message.textContent = '';
  if (!file) return;
  try {
    if (file.size > 48000) throw new Error();
    const candidate = fieldOutline(JSON.parse(await file.text()));
    if (revision !== previewRevision) return;
    fieldDraft = candidate.geometry;
    pick('boundary-path').setAttribute('d', candidate.path);
    pick('boundary-preview').hidden = false;
    pick('consent').disabled = false;
    message.textContent = 'راجع شكل القطعة قبل الموافقة. لم يُرسل الملف.';
  } catch (error) {
    if (revision === previewRevision && error.message === 'crossing-ring') {
      message.textContent = 'تتقاطع بعض أضلاع الحدود. صحّح رسم القطعة ثم أعد اختيار الملف. لم يُرسل الملف.';
      return;
    }
    if (revision === previewRevision && error.message === 'legacy-crs') {
      message.textContent = 'أعد تصدير الملف بصيغة GeoJSON (RFC 7946) وإحداثيات WGS84، دون تعريف نظام إحداثيات مخصص.';
      return;
    }
    if (revision === previewRevision) message.textContent = 'لا يمكن عرض الحدود. اختر مضلعًا صالحًا في اليمن بصيغة GeoJSON لا يتجاوز ٤٨ كيلوبايت.';
  }
});

function sentinelAcquisitionYear(observation) {
  if (observation.source !== 'Sentinel-2 L2A / Earth Search' ||
      typeof observation.date !== 'string' ||
      !/^20[1-9]\d-\d{2}-\d{2}$/.test(observation.date) ||
      typeof observation.datetime !== 'string' ||
      !/(?:Z|[+-]\d{2}:\d{2})$/.test(observation.datetime)) return null;
  const timestamp = new Date(observation.datetime);
  if (!Number.isFinite(timestamp.getTime()) ||
      timestamp.toISOString().slice(0, 10) !== observation.date) return null;
  return observation.date.slice(0, 4);
}

const num = new Intl.NumberFormat('ar-YE', {maximumFractionDigits: 3});
pick('study').addEventListener('submit', async (event) => {
  event.preventDefault();
  const mode = pick('mode').value;
  if (activeAnalysis) return;
  const controller = new AbortController();
  activeAnalysis = controller;
  list.replaceChildren();
  studyButton.disabled = true;
  status.textContent = 'جارٍ جلب صور القمر الصناعي والتحقق من التغطية…';
  try {
    const payload = {mode, start: pick('start').value, end: pick('end').value};
    if (mode === 'field') {
      if (!fieldDraft || !pick('consent').checked) {
        throw new Error('اختر ملف GeoJSON صالحًا وأكّد موافقة صاحب المزرعة.');
      }
      payload.geojson = fieldDraft;
      payload.consent = true;
    }
    const response = await fetch('/api/analyze', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(payload), signal: controller.signal
    });
    const result = await response.json();
    if (activeAnalysis !== controller) return;
    if (!response.ok) throw new Error(result.error);
    status.textContent = result.observations.length
      ? (result.study_kind === 'public-example' ? 'صور حقيقية لمنطقة تعليمية عامة، وليست تجربة على مزرعة متعاونة.' : 'نتائج الرصد من صور حقيقية للمنطقة المرفقة.')
      : 'لم نجد صورة تغطي الحقل بالكامل ويمكن قراءتها في الفترة المحددة. جرّب فترة أخرى.';
    if (result.outcome === 'no_catalog_candidates') {
      status.textContent = 'لم يرجع فهرس الصور أي مشهد مرشح في هذه الفترة. جرّب تواريخ أخرى.';
    } else if (result.outcome === 'candidates_unreadable') {
      status.textContent = 'وجدنا صورًا مرشحة، لكن لا توجد نتيجة قابلة للعرض. لا تُعتبر التغطية منعدمة لمجرد تعذّر القراءة.';
    } else if (result.outcome === 'insufficient_pixels') {
      status.textContent += ' الصور قُرئت، لكن البكسلات الصالحة لا تكفي، لذلك حُجب المؤشر.';
    }
    if (result.observations.length) {
      const usable = result.usable_dates;
      const count = ' التواريخ الصالحة: ' + num.format(usable) + ' من أصل هدف الرصد (' + num.format(result.target_usable_dates) + ').';
      status.textContent += count;
      if (usable < 2) status.textContent += ' ما تكفي هذه الصور لمقارنة أكثر من تاريخ.';
    }
    const failures = result.candidate_failure_counts;
    if (failures?.incomplete_raster_extent > 0) {
      status.textContent += ' بلاطات لا تشمل كامل الحدود: ' + num.format(failures.incomplete_raster_extent) +
        '. جرّب فترة رصد أخرى دون تغيير حدود القطعة.';
    }
    if (failures?.read_or_validation_unconfirmed > 0) {
      status.textContent += ' تعذّر قراءة مرشحين أو التحقق منهم دون سبب مؤكد: ' +
        num.format(failures.read_or_validation_unconfirmed) + '. تحقق من اتصال المصدر قبل إعادة المحاولة.';
    }
    if (result.catalog_has_more) status.textContent += ' النتائج عينة محدودة وليست كل الصور المتاحة.';
    for (const o of result.observations) {
      const row = document.createElement('li');
      const date = document.createElement('strong');
      date.textContent = o.date || 'تاريخ غير متوفر';
      const info = document.createElement('p');
      info.textContent = o.median_ndvi === null ? 'البيانات غير كافية لعرض قيمة المؤشر.' : 'وسيط NDVI: ' + num.format(o.median_ndvi);
      const coverage = document.createElement('p');
      const quality = o.quality;
      const formattedCoverage = num.format(o.coverage * 100);
      const formattedMinimum = Number.isFinite(quality?.minimum_coverage)
        ? num.format(quality.minimum_coverage * 100) : null;
      const coverageLabel = quality?.below_minimum_coverage && formattedCoverage === formattedMinimum
        ? 'أقل من ' + formattedMinimum : formattedCoverage;
      coverage.textContent = 'داخل المنطقة: ' + coverageLabel + '٪ صالح (' +
        num.format(o.valid_pixels) + ' من ' + num.format(o.field_pixels) + ' بكسل)';
      if (quality?.below_minimum_pixels && Number.isFinite(quality.minimum_valid_pixels)) {
        info.textContent += ' الحد الأدنى ' + num.format(quality.minimum_valid_pixels) + ' بكسل صالح.';
      }
      const source = document.createElement('small');
      source.dir = 'ltr';
      source.textContent = o.source + ' · ' + o.scene_id;
      row.append(date,info);
      if (o.status === 'usable' && Number.isFinite(o.median_ndvi)) {
        const value = document.createElement('meter');
        value.min = -1;
        value.max = 1;
        value.value = o.median_ndvi;
        value.setAttribute('aria-label', 'مؤشر الغطاء النباتي من سالب واحد إلى موجب واحد');
        row.append(value);
      }
      row.append(coverage,source);
      const year = sentinelAcquisitionYear(o);
      if (result.mode === 'live' && year) {
        const credit = document.createElement('small');
        credit.className = 'sentinel-attribution';
        credit.lang = 'en';
        credit.dir = 'ltr';
        credit.textContent = 'Contains modified Copernicus Sentinel data ' + year + '.';
        row.append(credit);
      }
      list.append(row);
    }
  } catch (error) {
    if (activeAnalysis === controller) status.textContent = error.message || 'تعذر التحليل؛ لم نعرض نتيجة بديلة.';
  } finally {
    if (activeAnalysis === controller) {
      activeAnalysis = null;
      studyButton.disabled = false;
    }
  }
});
