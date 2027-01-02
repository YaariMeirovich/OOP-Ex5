/* What the buttons and forms of index.html do. A page holds only names (data-click="goHome", data-click="showCourseTab:work"),
   so the browser may refuse every script that is written inside a page (Content-Security-Policy in app.py).
   data-click, data-submit, data-change, data-keydown and data-toggle: the event. data-backdrop: a click beside the window that is open. */
{
  // Functions of the other files, called with the word after the colon, if there is one. They are looked up when they are
  // needed, because the quick tour puts its own in place of some of them.
  const plain = new Set([
    'addStudents', 'captureClassPhoto', 'chooseImportFile', 'leaveAsk', 'closeClassCamera', 'closeEditAssignment',
    'closeJoinCourseDialog', 'closeSubmitPopup', 'confirmRestartAttendance', 'copyCurrentCourseId',
    'copyMobilePhotoLink', 'createCourse', 'deleteAllNotifications', 'deleteCurrentAssignment',
    'deleteCurrentCourse', 'deleteCurrentLecture', 'endLecture', 'estimateFromPhotos', 'generateVideoSummary',
    'goBackToCourse', 'goHome', 'goToOpenPoll', 'hidePhoneQrLarge', 'loadAssignmentSubmissions', 'logout',
    'markAllNotificationsRead', 'openCreateAssignmentUI', 'openEditAssignment', 'openSubmitPopup',
    'openTestAccount', 'postSessionForumMessage', 'promptEnrollCourse', 'refreshConceptForm', 'renameCurrentCourse',
    'renameCurrentLecture', 'reopenCheckins', 'requestOtp', 'retakeClassPhoto', 'returnToCheckin',
    'saveSessionSummary', 'scanAttendance', 'setSessionTab', 'showCourseTab', 'showPhoneQrLarge', 'skipCheckin',
    'startCameraScanner', 'stopCameraScanner', 'submitAssignment', 'submitManualCount', 'switchClassCamera',
    'toggleAttendanceQr', 'toggleInvite', 'toggleNotificationPanel', 'togglePollComposer', 'toggleSideCourses',
    'tryRole', 'updateAssignmentBriefName', 'updateEditedFileName', 'updateEstimateButton', 'updateScanEntry',
    'useCapturedClassPhoto', 'useInvite', 'verifyOtp',
  ]);
  // These need the event or the element, or say more than one name.
  const special = {
    'SCAreaHelp.close': () => SCAreaHelp.close(),
    'SCDrafts.create': () => SCDrafts.create(),
    'SCDrafts.remove': () => SCDrafts.remove(),
    'SCDrafts.rename': () => SCDrafts.rename(),
    'SCDrafts.start': () => SCDrafts.start(),
    'SCLive.project': () => SCLive.project(),
    'SCTour.closeHelp': () => SCTour.closeHelp(),
    'SCTour.finish': (event, button, word) => SCTour.finish(word),
    'SCTour.help': () => SCTour.help(),
    'SCTour.skip': () => SCTour.skip(),
    'SCTour.start': () => SCTour.start(),
    'SC_I18N.toggle': () => { SC_I18N.toggle(); showPageTitle(); },
    addPollOption: () => addPollOptionField('', true),
    chooseEmailUpdates: (event, box) => chooseEmailUpdates(box),
    chooseQrPicture: () => byId('qr-picture').click(),
    closeCreateAssignment: () => openCreateAssignmentUI(false),
    createCourseAssignment,
    createSessionPollFromForm,
    downloadCourseAttendance: (event, button) => downloadCourseAttendance(button),
    dropPollDraft: () => { togglePollComposer(false); forgetPollDraft(); focusIfLost(byId('btn-create-poll')); },
    importSubmissions: (event, input) => importSubmissions(input),
    openSmartScan: (event, button) => openSmartScan(button),
    pickForumSlide: () => { forum.slidePicked = true; },
    refreshCurrentView: () => refreshCurrentView(true),
    reload: () => location.reload(),
    saveEditedAssignment,
    scanQrPicture: (event, input) => scanQrPicture(input),
    sendWithCtrlEnter: event => {
      if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) { event.preventDefault(); postSessionForumMessage(); }
    },
    showAttendanceNames: (event, button) => showAttendanceNames(button.getAttribute('aria-expanded') !== 'true'),
    showCheckinNames: (event, button) => showCheckinNames(button.getAttribute('aria-expanded') !== 'true'),
    showVideoName: (event, input) => { byId('video-drop-name').textContent = input.files[0]?.name || 'Choose a video file'; },
    submitJoinCourse,
    summarizeFromTranscript: (event, button) => summarizeFromTranscript(button),
    sureNo: () => answerSure?.(false),
    sureYes: () => answerSure?.(true),  // a second press finds no question
    takeRoomPhoto: (event, input) => { classPhoto.set(input.files[0]); input.value = ''; },
  };

  function run(event, element, action) {
    const [name, word] = action.split(':');
    if (special[name]) special[name](event, element, word);
    else if (plain.has(name)) window[name](...(word === undefined ? [] : [word]));
  }

  for (const kind of ['click', 'submit', 'change', 'keydown', 'toggle']) {
    for (const element of document.querySelectorAll(`[data-${kind}]`)) {
      element.addEventListener(kind, event => {
        if (kind === 'submit') event.preventDefault();  // the page never reloads
        run(event, element, element.dataset[kind]);
      });
    }
  }
  for (const element of document.querySelectorAll('[data-backdrop]')) {
    element.addEventListener('click', event => { if (event.target === element) run(event, element, element.dataset.backdrop); });
  }
}
