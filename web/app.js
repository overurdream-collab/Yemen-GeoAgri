'use strict';
const pick = (id) => document.getElementById(id);
const status = pick('status');
const list = pick('observations');
pick('mode').addEventListener('change', () => {
  pick('fieldbox').hidden = pick('mode').value !== 'field';
});
const num = new Intl.NumberFormat('ar-YE', {maximumFractionDigits: 3});
pick('study').addEventListener('submit', async (event) => {
  event.preventDefault();
  const mode = pick('mode').value;
  const button = event.target.querySelector('button');
  list.replaceChildren();
  button.disabled = true;
  status.textContent = 'جارٍ جلب صور القمر الصناعي والتحقق من التغطية…';
  try {
    const payload = {mode, start: pick('start').value, end: pick('end').value};
    if (mode === 'field') {
      const file = pick('file').files[0];
      if (!file || file.size > 48000 || !pick('consent').checked) {
        throw new Error('اختر ملف GeoJSON لا يتجاوز ٤٨ كيلوبايت وأكّد موافقة صاحب المزرعة.');
      }
      try { payload.geojson = JSON.parse(await file.text()); }
      catch { throw new Error('الملف لا يحتوي على GeoJSON صالح.'); }
      payload.consent = true;
    }
    const response = await fetch('/api/analyze', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    status.textContent = result.observations.length
      ? (result.study_kind === 'public-example' ? 'صور حقيقية لمنطقة تعليمية عامة، وليست تجربة على مزرعة متعاونة.' : 'نتائج الرصد من صور حقيقية للمنطقة المرفقة.')
      : 'لم نجد صورة تغطي الحقل بالكامل ويمكن قراءتها في الفترة المحددة. جرّب فترة أخرى.';
    if (result.observations.length) {
      const usable = result.usable_dates;
      const count = ' التواريخ الصالحة: ' + num.format(usable) + ' من أصل هدف الرصد (' + num.format(result.target_usable_dates) + ').';
      status.textContent += count;
      if (usable < 2) status.textContent += ' ما تكفي هذه الصور لمقارنة أكثر من تاريخ.';
      if (result.catalog_has_more) status.textContent += ' النتائج عينة محدودة وليست كل الصور المتاحة.';
    }
    for (const o of result.observations) {
      const row = document.createElement('li');
      const date = document.createElement('strong');
      date.textContent = o.date || 'تاريخ غير متوفر';
      const info = document.createElement('p');
      info.textContent = o.median_ndvi === null ? 'البيانات غير كافية لعرض قيمة المؤشر.' : 'وسيط NDVI: ' + num.format(o.median_ndvi);
      const coverage = document.createElement('p');
      coverage.textContent = 'داخل المنطقة: ' + num.format(o.coverage * 100) + '٪ صالح (' + num.format(o.valid_pixels) + ' بكسل)';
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
      row.append(coverage,source);list.append(row);
    }
  } catch (error) {
    status.textContent = error.message || 'تعذر التحليل؛ لم نعرض نتيجة بديلة.';
  } finally {
    button.disabled = false;
  }
});
