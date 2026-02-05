# GitHub Upload & Release Guide

This guide will help you upload your project to GitHub and create a release so others can download the software.

## Part 1: Initial Upload to GitHub

1.  **Create a Repository**
    - Go to [GitHub.com](https://github.com) and sign in.
    - Click the "+" icon in the top right -> **New repository**.
    - **Repository name**: `NeuroConvert` (or your preferred name).
    - **Description**: "Advanced Video Audio Engine & Downloader".
    - **Public/Private**: Choose Public if you want to share it easily.
    - **Initialize**: Do NOT check "Add a README" (we already have one).
    - Click **Create repository**.

2.  **Push Code**
    - Open your terminal (Command Prompt or PowerShell) in this project folder.
    - Run these commands one by one:
      ```bash
      git init
      git add .
      git commit -m "Initial commit of NeuroConvert v2"
      git branch -M main
      git remote add origin https://github.com/YOUR_USERNAME/NeuroConvert.git
      git push -u origin main
      ```
      *(Replace `YOUR_USERNAME` with your actual GitHub username)*

## Part 2: Creating a Release (Downloadable Files)

To make it easy for users to download the app without installing Python, use GitHub Releases.

1.  **Prepare the Files**
    - Make sure you have built the latest exe: `pyinstaller main.spec`.
    - Go to the `dist` folder.
    - Right-click `NeuroConvert.exe` -> **Send to** -> **Compressed (zipped) folder**. Name it `NeuroConvert_Win64.zip`.
    - Also zip the `extension` folder if you want to share that separately, or include it in the main zip.

2.  **Create Release on GitHub**
    - Go to your repository page on GitHub.
    - Click **Releases** on the right sidebar (or "Create a new release").
    - **Choose a tag**: Type `v2.0` and click "Create new tag".
    - **Release title**: `NeuroConvert v2.0 Release`.
    - **Description**:
      ```markdown
      ## Changes
      - Initial release of NeuroConvert v2.
      - Includes standalone executable and browser extension.
      
      ## How to Install
      1. Download `NeuroConvert_Win64.zip`.
      2. Extract and run `NeuroConvert.exe`.
      3. Load the extension in Chrome/Edge Developer Mode.
      ```
    - **Attach binaries**: Drag and drop your `NeuroConvert_Win64.zip` into the box.
    - Click **Publish release**.

## Updating in the Future
When you make code changes:
1.  `git add .`
2.  `git commit -m "Description of changes"`
3.  `git push`
4.  Build new exe and create a new Release (e.g., `v2.1`).
