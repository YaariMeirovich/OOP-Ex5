/* Runs in the head, before the page is drawn. The light look is drawn from nothing (css/studio), so the older rules step
   aside. The other looks build on them. */
if (getComputedStyle(document.documentElement).getPropertyValue('--look').trim() === 'studio') {
  document.documentElement.classList.add('studio');
  document.querySelectorAll('.old-look').forEach(link => { link.disabled = true; });
} else {
  const fonts = document.getElementById('web-fonts');  // the phone page has none
  if (fonts) fonts.href = fonts.dataset.href;
}
