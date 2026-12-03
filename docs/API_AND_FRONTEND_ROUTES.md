# CampusFix API and Frontend Route Reference

This document describes the APIs and frontend screens currently implemented in the CampusFix workspace.

## 1. Harmful Message Flagging Logic

CampusFix uses two moderation paths.

### A. Automatic pre-publication moderation

Before a community message is published, `POST /community/publish` sends the message text to the moderation service.

The moderation service checks in this order:

1. Rejects empty messages.
2. Uses quick regex checks for egregious abuse, threats, and phone-number doxxing.
3. Sends the message to Groq/Qwen with instructions that distinguish constructive criticism from targeted harmful content.
4. Expects a JSON decision containing:
   - `allowed`
   - `category`
   - `severity`
   - `reason`

Constructive criticism is allowed. The automatic filter rejects content such as targeted profanity, threats, hate speech, sexual harassment, bullying, doxxing, and spam.

If moderation rejects the message:

- The message is not written to the public community feed.
- A record is created in `flagged_messages`.
- The real author name and email are retained for the college admin review queue.
- The record source is `pre_moderation_block`.

If moderation allows the message:

- The message is stored in `community_messages`.
- Only a pseudonym is included in public response data.
- The real author ID remains in the database for audit/security purposes and is not returned to the public UI.
- A background task performs privacy-preserving analytics processing.

### B. Community reporting after publication

Any student can report an already published message using `POST /community/report-message`.

This adds the following fields to the published message:

- `flagged: true`
- `flag_reason`

The college admin can review both pre-moderation blocks and user-reported messages through:

- `GET /admin/flagged-messages`
- `POST /admin/flagged-messages/{message_id}/resolve?action=dismiss`
- `POST /admin/flagged-messages/{message_id}/resolve?action=delete`

Resolving a pre-moderation block marks it dismissed or deletes its log. Resolving a live reported message dismisses the flag or deletes the community message from the feed.

The review queue is college-scoped, so one college's moderation records are not mixed with another college.

## 2. Backend APIs

### Authentication: `/auth`

| Method | Route | Purpose |
|---|---|---|
| POST | `/auth/check-domain` | Check whether an email domain belongs to a registered college |
| POST | `/auth/send-otp` | Send a verification OTP |
| POST | `/auth/verify` | Verify an OTP and create a student account |
| POST | `/auth/staff-login` | Login for super admins, college admins, and representatives |
| POST | `/auth/student-login` | Login for students |
| GET | `/auth/me` | Return the authenticated profile |

### Reports: `/reports`

| Method | Route | Purpose |
|---|---|---|
| POST | `/reports/route` | Preview AI department routing |
| POST | `/reports` | Create a report and route it to a department |
| GET | `/reports` | List reports visible to the authenticated role |
| GET | `/reports/{report_id}` | Get report details |
| POST | `/reports/{report_id}/status` | Update report status |
| POST | `/reports/{report_id}/messages` | Add a report conversation message |
| DELETE | `/reports/{report_id}` | Delete an eligible report |

### Community: `/community`

| Method | Route | Purpose |
|---|---|---|
| POST | `/community/moderate` | Check text moderation without publishing |
| POST | `/community/publish` | Moderate and publish a community message |
| GET | `/community/messages` | Get community messages for the authenticated user's college |
| POST | `/community/messages/{message_id}/upvote` | Toggle an upvote |
| POST | `/community/report-message` | Report an already published message |
| DELETE | `/community/messages/{message_id}` | Delete a permitted community message |

### Documents: `/documents`

| Method | Route | Purpose |
|---|---|---|
| POST | `/documents/upload` | Upload and preview a document |
| POST | `/documents/publish` | Publish an uploaded document |
| GET | `/documents` | List documents |
| DELETE | `/documents/{doc_id}` | Delete a document |

### Assist: `/assist`

| Method | Route | Purpose |
|---|---|---|
| POST | `/assist/ask` | Ask the RAG assistant and optionally obtain report routing |

### Admin Insights: `/insights`

| Method | Route | Purpose |
|---|---|---|
| POST | `/insights/ask` | Ask the admin insights assistant |
| GET | `/insights/stats` | Get college-scoped dashboard metrics and issue overview |

### College Administration: `/admin`

| Method | Route | Purpose |
|---|---|---|
| POST | `/admin/colleges` | Create a college |
| GET | `/admin/colleges` | List colleges |
| PUT | `/admin/colleges/{college_id}` | Update a college |
| DELETE | `/admin/colleges/{college_id}` | Delete a college and associated tenant data |
| GET | `/admin/admins` | List college administrators |
| POST | `/admin/admins` | Create a college administrator |
| DELETE | `/admin/admins/{admin_id}` | Delete a college administrator |
| POST | `/admin/domains` | Add a college email domain |
| POST | `/admin/departments` | Create a department |
| GET | `/admin/departments` | List departments |
| PUT | `/admin/departments/{dept_id}` | Update a department |
| DELETE | `/admin/departments/{dept_id}` | Delete a department |
| POST | `/admin/reps` | Create a department representative |
| GET | `/admin/reps` | List representatives |
| PUT | `/admin/reps/{rep_id}` | Update a representative |
| DELETE | `/admin/reps/{rep_id}` | Delete a representative |
| POST | `/admin/teachers` | Create a teacher record |
| GET | `/admin/teachers` | List teacher records |
| DELETE | `/admin/teachers/{teacher_id}` | Delete a teacher record |
| GET | `/admin/flagged-messages` | Get the college moderation review queue |
| POST | `/admin/flagged-messages/{message_id}/resolve` | Dismiss or delete a flagged item |

### Health

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Check backend health and active configuration |

There are currently **48 backend routes**: 47 route decorators plus `/health`.

## 3. Frontend Routes and Screens

The frontend uses Expo Router. Parenthesized route folders are route groups and are not usually shown as URL segments.

### Shared

| Route | File | Purpose |
|---|---|---|
| `/` | `mobile/app/index.tsx` | Loading and role-based redirect |
| `/(auth)/login` | `mobile/app/(auth)/login.tsx` | Login, signup, and OTP verification |

### Student

| Route | File | Purpose |
|---|---|---|
| `/(student)/assist` | `mobile/app/(student)/assist.tsx` | RAG assistant and report suggestion |
| `/(student)/reports` | `mobile/app/(student)/reports.tsx` | Create and track reports |
| `/(student)/community` | `mobile/app/(student)/community.tsx` | Community discussion and message reporting |

### Department Representative

| Route | File | Purpose |
|---|---|---|
| `/(rep)/inbox` | `mobile/app/(rep)/inbox.tsx` | Department report inbox |
| `/(rep)/upload` | `mobile/app/(rep)/upload.tsx` | Upload notices or documents |

### College Admin

| Route | File | Purpose |
|---|---|---|
| `/(admin)/dashboard` | `mobile/app/(admin)/dashboard.tsx` | College overview, KPIs, issue table, and analytics |
| `/(admin)/documents` | `mobile/app/(admin)/documents.tsx` | Document management |
| `/(admin)/management` | `mobile/app/(admin)/management.tsx` | Departments, representatives, domains, and campus setup |
| `/(admin)/flagged` | `mobile/app/(admin)/flagged.tsx` | Harmful-message moderation queue |

### Super Admin

| Route | File | Purpose |
|---|---|---|
| `/(superadmin)/colleges` | `mobile/app/(superadmin)/colleges.tsx` | Multi-college and college-admin management |

The application has **12 navigable screen routes** and **5 layout/navigation files**.
