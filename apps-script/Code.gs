/**
 * Fares portfolio: Drive folder feed.
 * Lists every video in your portfolio folder (and its sub-folders) as JSON.
 * The GitHub sync reads this list, downloads new videos and publishes them to the site.
 *
 * Deploy: Deploy > New deployment > Web app
 *   Execute as: Me    |    Who has access: Anyone
 */

const FOLDER_ID = '10-mHzuY3NUlqcbXUuYoyam96eYUYa_WN';

function doGet() {
  const files = [];
  collect_(DriveApp.getFolderById(FOLDER_ID), '', files);
  files.sort(function (a, b) { return b.created < a.created ? -1 : 1; }); // newest first
  const body = JSON.stringify({ updated: new Date().toISOString(), files: files });
  return ContentService.createTextOutput(body).setMimeType(ContentService.MimeType.JSON);
}

// Sub-folders become filter categories on the site (e.g. "UGC Ads", "Motion Graphics").
function collect_(folder, category, out) {
  const it = folder.getFiles();
  while (it.hasNext()) {
    const f = it.next();
    const mime = f.getMimeType();
    if (mime.indexOf('video/') !== 0 || f.isTrashed()) continue;
    out.push({
      id: f.getId(),
      name: f.getName(),
      mimeType: mime,
      size: f.getSize(),
      created: f.getDateCreated().toISOString(),
      updated: f.getLastUpdated().toISOString(),
      description: f.getDescription() || '',
      category: category
    });
  }
  const subs = folder.getFolders();
  while (subs.hasNext()) {
    const s = subs.next();
    if (!s.isTrashed()) collect_(s, category || s.getName(), out);
  }
}

// Run once from the editor to approve access and check the output in the log.
function test() {
  const files = [];
  collect_(DriveApp.getFolderById(FOLDER_ID), '', files);
  Logger.log(files.length + ' videos found');
  Logger.log(JSON.stringify(files.slice(0, 3), null, 2));
}
