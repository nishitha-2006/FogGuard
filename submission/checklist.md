# Winter Hacks submission checklist

**The local demo passes. The entry is still missing the final public revision, a verified YouTube link, and team-side submission and eligibility confirmations.**

The official event opened **December 17, 2026 at 8:00 a.m. IST** and lists the submission deadline as **December 20, 2026 at midnight IST**. It accepts local use of AWS open-source tools, including Strands Agents. The video must show that use. Judges evaluate the submitted materials. A public app deployment URL is outside the three submission deliverables listed in the rules. [Winter Hacks overview and submission entry point](https://www.wemakedevs.org/aws/winter) · [Official rules](https://www.wemakedevs.org/aws/winter/rules)

## Required submission items

| Requirement | Status | What remains |
| --- | --- | --- |
| Public repository | **Public, final revision pending.** GitHub confirms the repository is public and defaults to `main`. At inspection the published branches pointed to `4c8e493`. Local `upto3` had newer commit `c51330b` plus uncommitted changes. | Review and publish the final revision without rewriting history. Check the exact repository or branch URL in a signed-out browser and ensure it contains the final README and application. [Current GitHub repository](https://github.com/nishitha-2006/FogGuard) |
| Recorded demo under three minutes | **Final MP4 verified. YouTube URL pending.** The [2:35 video](fogguard-demo.mp4) records the live application and the local Strands test. | Upload it as public or unlisted and watch the link signed out. [Video notes](fogguard-video-notes.md) |
| Short write-up | **Ready.** The copy covers the driver problem, the implementation, AWS use and AI tool disclosure. | Paste the [write-up](write-up.md) into the form as required. |
| Demonstrated AWS use | **Local Strands execution recorded and verified.** The video shows the passing test and its assertions, with the model and weather inputs labeled as controlled. | Live AWS hosting and Bedrock calls are outside the verified demo scope. |
| Team registration and eligibility | **Participant confirmation needed.** The rules require individual tour registration and event check-in. Teams may have one to four eligible students. Each member must qualify as an enrolled university student in India aged 18 or older, and may enter only one team for this hackathon. | Confirm each member’s eligibility, registration and check-in privately. |
| AWS Builder Center enrollment | **Participant verification needed.** Student enrollment verification is mandatory. The general entry rules allow it before or after submission. | Each member completes **Verify now** on the event page in their own profile. Candidates pursuing the fast-track interview should check its separate class-year and verification requirements. [Official verification section](https://www.wemakedevs.org/aws/winter) |
| New work during the event | **Local history aligned with the window.** The earliest locally visible commit was December 18 at 22:53 IST. | Confirm actual project start and authorship. Commit timestamps do not establish when off-repository work began. |
| Credits, licenses and conduct | **Project disclosures recorded.** The README credits providers, dependencies and generated artwork. The write-up lists the AI tools used. | Confirm permission and attribution for any additional clips, media or code the team adds. Follow organizer conduct rules. |
| Official form and receipt | **Pending.** No submission or receipt was verified. | Submit once per team on the Winter Hacks form before the event deadline. Save the confirmation. |

## Evidence prepared

- [README and reproducible local setup](../README.md), [architecture](../docs/architecture.md), and [screenshots with provenance](../docs/screenshots/README.md).
- [Short pitch](pitch.md), [recording script](demo-script.md), and [form-ready write-up](write-up.md).
- [QA report](../docs/testing-audit.md) and [AWS deployment status](../docs/aws-deployment-report.md).

The documented default local startup passed on ports 8000 and 5173, including the Vite proxy and live Denver–Golden route evidence. The focused local Strands execution passed. A limited signature scan found no recognized credentials in the inspected source and Git history. Only the two example dotenv files are tracked. Public AWS hosting, hosted authentication, live Bedrock and scheduled email delivery remain unverified.
