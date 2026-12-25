/* What the quick tour shows and says, for a student and for a lecturer. guide.js puts the light and the card on it.
   Every stop: a title, one short sentence, open() that brings its page, and targets, what the light stands on, the best first.
   A smaller part of the target follows for a small window, where the card would cover the whole. next holds the events of the app
   that mean the person already did it and is at the next stop. */
window.SCStops = (() => {
  const {COURSE, LECTURE, set, tell} = SCSample;
  let timer = null;  // what happens by itself while a stop is on the screen: slides that move, students who come in
  const every = (wait, work) => { timer = setInterval(() => { if (work() === false) clearInterval(timer); else tell(); }, wait); };
  const inLecture = async tab => {
    set({live: true, checkedIn: true});
    if (currentSessionId !== LECTURE || !currentSessionIsActive || byId('session-view-section').classList.contains('hidden')) await openLecture(LECTURE);
    else await refreshSessionStatus();
    if (!SCSample.staff) showCheckinDone();
    setSessionTab(tab);
    tell();
  };

  const STUDENT = [
    {title: 'Your lecture', text: 'Press your course to enter today’s lecture.', next: ['sc:lecture', 'sc:course'],
      open: () => { set({live: true, checkedIn: false, slide: 1}); goHome(); },
      targets: ['#courses-list .course-card', '#courses-list .course-card-footer']},
    {title: 'Check in', text: 'In class you scan the code on the board. Here one press is enough.',
      open: async () => {
        set({live: true, checkedIn: false, slide: 1});
        checkedInAt = 0; skippedFor = null;
        clearTimeout(doneTimer); clearCheckinCard();
        await openLecture(LECTURE);
      },
      targets: ['#student-checkin-controls .btn-live', '#checkin-result .checkin-card-msg', '#student-attendance-closed']},
    {title: 'The slides', text: 'When the lecturer changes slides, your screen shows the same slide.',
      open: async () => {
        set({slide: 1});
        await inLecture('forum');
        every(2600, () => { const {slide} = SCLive.view(); if (slide >= SCSample.slides) return false; set({slide: slide + 1}); });
      },
      targets: ['#live-stage .ls-board', '#live-stage .ls-nav']},
    {title: 'Something is not clear?', text: 'Press “I’m lost” and only the lecturer knows, or ask a question.',
      open: () => { set({slide: 2}); return inLecture('forum'); },
      targets: ['#live-stage .ls-side', '#live-stage .ls-two-buttons', '#live-stage .ls-pulse']},
    {title: 'Polls', text: 'Choose an answer, and then you see what the class thinks.',
      open: () => { set({slide: 2}); return inLecture('polls'); },
      targets: ['#session-polls-list .poll-card', '#session-polls-list .pv-options', '#session-polls-list .sc-poll-option']},
    {title: 'After class', text: 'The slides stay here, and practice and homework are beside them.',
      open: async () => { set({live: false, checkedIn: true}); await openLecture(LECTURE); setSessionTab('practice'); SCLive.show(1); },
      targets: ['.session-tabs']}
  ];

  const ready = () => set({live: false, begun: false, came: 0, votes: 0, slide: 1, counted: null, approved: false, checkIn: true});
  const LECTURER = [
    {title: 'Your course', text: 'Press the course to open it. “New course” adds another one.', next: ['sc:course'],
      open: () => { ready(); goHome(); },
      targets: ['#courses-list .course-card', '#courses-list .course-card-footer']},
    {title: 'Start a lecture', text: 'A new lecture opens in preparation. When class begins, start it, and it opens for the students.', next: ['sc:lecture'],
      open: async () => { ready(); await openCourseView(COURSE); showCourseTab('lectures'); },
      targets: ['#btn-new-lecture', '#btn-start-draft']},
    {title: 'Attendance', text: 'Students scan this code, and you see how many came in.',
      open: async () => {
        set({begun: true, came: 3, counted: null, approved: false, checkIn: true, slide: 1});
        await inLecture('attendance');
        await loadLecturerLiveState();
        every(900, () => { if (SCSample.came >= 18 || !SCSample.checkIn) return false; set({came: SCSample.came + 1}); });
      },
      // Whoever closes the check-in goes on to count the room, and then to approve.
      get targets() { return SCSample.approved ? ['#session-attendance-summary'] : SCSample.checkIn ? ['.sc-qr-card', '#live-qr-img', '#live-qr-text'] : SCSample.counted === null ? ['.sc-photo-card .headcount-form'] : ['.sc-verify-card', '#attendance-crosscheck']; }},
    {title: 'The slides', text: 'You move the slides for the whole class, and see how many are lost.',
      open: () => { set({begun: true, came: 18, slide: 1}); return inLecture('attendance'); },
      targets: ['#live-stage .ls-body', '#live-stage .ls-nav']},
    {title: 'Polls', text: 'Ask the class a question, and the answers come in here.',
      open: async () => {
        set({begun: true, came: 18, slide: 2, votes: 4});
        await inLecture('polls');
        every(700, () => { if (SCSample.votes >= 18 || !SCSample.polling) return false; set({votes: SCSample.votes + 2}); });
      },
      targets: ['#session-polls-list .poll-card', '#session-polls-list .pv-options', '#session-polls-list .sc-poll-option']},
    {title: 'After class', text: 'Here you see what was not understood. The summary and attendance are in the tabs.',
      open: async () => { set({begun: true, live: false, came: 18, votes: 18}); await openLecture(LECTURE); setSessionTab('unclear'); SCLive.show(2); },
      targets: ['#unclear-box .un-topics', '#unclear-box .un-topics .un-words', '.session-tabs']}
  ];
  return {list: SCSample.staff ? LECTURER : STUDENT, rest: () => clearInterval(timer)};
})();
