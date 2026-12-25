/* The rooms of the light look (css/studio): the cover of every course, and the tabs of the lecture on a phone.
   It moves nothing in the other looks. */
(function () {
  if (!document.documentElement.classList.contains('studio')) return;

  /* Every course has one drawing, chosen from its code, so it is the same book everywhere */
  const COVERS = ['stack', 'plane', 'tree', 'wave', 'arch', 'orbit'];
  const coverOf = code => {
    const number = Number(/\d+/.exec(code || '')?.[0]) || [...String(code)].reduce((sum, letter) => sum + letter.charCodeAt(0), 0);
    return COVERS[(number + 1) % COVERS.length];
  };
  document.addEventListener('sc:courses', ({detail: {courses}}) => {
    document.querySelectorAll('#courses-list .course-card').forEach(card => { card.dataset.cover = coverOf(card.dataset.courseId); });
    const live = courses.find(course => course.live);
    if (live) byId('home-live').dataset.cover = coverOf(live.course_id);
  });
  document.addEventListener('sc:course', ({detail}) => { byId('course-view-section').dataset.cover = coverOf(detail.courseId); });

  /* The tabs stand at the bottom of a phone, far from the part they open */
  document.querySelector('.session-tabs').addEventListener('click', event => {
    if (event.target.closest('[role="tab"]')) bringIntoView(() => document.querySelector('.session-extras-grid'));
  });
})();
