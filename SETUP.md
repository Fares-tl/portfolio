# Fares portfolio: setup guide

How it works once it's set up:

1. You upload a video to your Google Drive **Recent Work** folder.
2. Every 3 hours, GitHub checks the folder, downloads anything new and makes web versions of it:
   the full video, a 6-second silent preview loop, and a cover image.
3. Cloudflare publishes the updated site on your domain.

Everything is free except the domain (about $10–11 a year). Setup takes about 20 minutes, once.

---

## Step 1. Google Apps Script: lets GitHub see your Drive folder (5 min)

1. Go to https://script.google.com and click **New project**. Name it "Portfolio feed".
2. Delete the sample code, paste everything from `apps-script/Code.gs`, and save.
3. In the function menu at the top, pick `test` and click **Run**. Approve the access prompt with your Google
   account (click *Advanced* > *Go to Portfolio feed* if Google warns you; it's your own script).
4. Click **Deploy > New deployment**, choose **Web app**, and set:
   - Execute as: **Me**
   - Who has access: **Anyone**
5. Click **Deploy** and copy the **Web app URL** (it ends with `/exec`). You need it in step 3.

> If you deployed the older version of this script before: paste the new code, then use
> **Deploy > Manage deployments > Edit (pencil) > Version: New version > Deploy**. The URL stays the same.

## Step 2. GitHub: stores the site and runs the sync (5 min)

1. Create a free account at https://github.com if you don't have one.
2. Click **+ > New repository**. Name it `portfolio`. Public or Private both work. Click **Create repository**.
3. On the new repository page, click **uploading an existing file**.
4. Unzip `Fares-Portfolio-site.zip` and drag **everything inside the folder** into the upload area
   (`index.html`, `SETUP.md`, and the `apps-script`, `data`, `media`, `scripts` and `.github` folders).
   Click **Commit changes**.

> **On a Mac, the `.github` folder is hidden.** Press **Cmd + Shift + .** in Finder to show it before dragging.
> If it still doesn't upload, click **Add file > Create new file**, type the name
> `.github/workflows/sync.yml`, paste the contents of that file from the zip, and commit.

## Step 3. Connect GitHub to your Drive (2 min)

1. In your repository, go to **Settings > Secrets and variables > Actions**.
2. Click **New repository secret**. Name: `APPS_SCRIPT_URL`. Secret: the URL from step 1. Click **Add secret**.
3. Open the **Actions** tab. If GitHub asks, click **I understand my workflows, go ahead and enable them**.
4. Click **Sync videos from Google Drive** on the left, then **Run workflow > Run workflow**.

The first run downloads and encodes all your videos, so it takes a while (roughly 20–40 minutes for 39 videos).
A green check means it worked: the `media` folder now holds your videos and `data/videos.json` lists them.
If a video is skipped, open the run's log: it says which file and why (usually the file isn't shared as
"Anyone with the link").

## Step 4. Cloudflare: puts the site online, on your domain (5 min)

1. Create a free account at https://dash.cloudflare.com.
2. Go to **Workers & Pages > Create > Pages > Connect to Git**, and choose your `portfolio` repository.
3. Build settings: **Framework preset: None**, **Build command: empty**, **Build output directory: `/`**.
   Click **Save and Deploy**. You get a free `*.pages.dev` address right away. Open it and check everything.
4. Buy your domain at **Domain Registration > Register Domains** (around $10–11 a year for a `.com`).
5. Back in your Pages project: **Custom domains > Set up a custom domain**, and enter your domain. Cloudflare
   sets up the DNS and HTTPS for you.

Every time the sync adds a video, Cloudflare republishes the site by itself within a minute or two.

---

## Day to day

- **Adding work:** upload the video to the Drive folder. It shows up on the site within about 3 hours.
  Want it now? GitHub > **Actions > Sync videos from Google Drive > Run workflow**.
- **Removing work:** delete or move the file out of the Drive folder. It leaves the site at the next sync.
- **The file name becomes the title.** The first word is the brand (big text), the rest is the italic subtitle.
  `Lumea_SkincareAd_9x16.mp4` shows as **Lumea** *Skincare*. Tags like `9x16`, `v2`, `final`, `Upwork` are removed.
- **Hook versions are grouped into one project.** Name them `Brand_Hook1`, `Brand_Hook2`… (or `HookA`, `H1`).
  Visitors can switch hooks live on the site.
- **Categories:** put videos in sub-folders (e.g. `UGC Ads`) and each sub-folder becomes a filter. Without
  sub-folders, "UGC" in the name means *UGC Ads*, restaurants, real estate and shops go to *Local Business*,
  and everything else is *Product Ads*.
- **Choose your "Selected work":** in Drive, right-click a video > *File information* > *Details* > *Description*:
  ```
  featured: yes
  title: Lumea
  subtitle: Glow Serum
  note: 15-second launch ad for TikTok and Reels.
  ```
  Every line is optional. Up to 6 projects marked `featured: yes` get the big full-screen chapters.
  Without any marked, the site picks 5 projects from different brands.
- **Hide a video** without deleting it: add its Drive file ID to `hidden: []` at the top of `index.html`.

## Rename these files before going live

- `36BFCD78-0DBD-…FA7.mov` and `58FBF20E-3FE0-…809.mov` (show as "Featured Edit")
- `UGC caption 2.mp4` and `UGC model 2.mp4` (show as "UGC Ad"; add the brand name)
- `filtre-robinet-Only Joachim - Hook 1.mp4`, `Real_Estate_Reel.mp4`, `POP PARTIE FINAL CTA AD.mp4`
  (put the brand name first)

## Check the copy

The FAQ, the services and the approach describe how you work (English and French, hook versions, approval
before production). Edit any line in `index.html` that doesn't match your terms.

## Good to know

- **Opening `index.html` straight from your computer** shows the site with still Drive images and the Drive
  player. The real version, with every video playing, appears once the site is online (step 4).
- **GitHub pauses scheduled runs after 60 days without any change to the repository.** If you don't upload
  anything for two months, GitHub emails you; click **Enable workflow** in the Actions tab.
- Each video is kept under 24 MB so it fits Cloudflare's 25 MB per-file limit. Long videos are compressed
  a little more to fit.
