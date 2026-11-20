# Transport rollback

The last screen before the crew workspace is preserved exactly in `app/transport-legacy.tsx`. In the ambulance-route tab, choose **기존 경로 화면** to use it immediately. Returning to the crew workspace starts a new local session.

Full baseline: commit `c984d454ee9ce5b8a60f83e7f4f9d63bc1e5c838`, branch `backup/transport-before-20261109`, saved Sites version **11** (`appgprj_6aedb6fe11d88191ade3bace16fb75f9~appgver_a2eb0c7aa0108191be90abfa7476e579`) in project `appgprj_6aedb6fe11d88191ade3bace16fb75f9`.

To restore the whole published site, deploy that saved version through Sites. Do not delete versions or force-push. For source work, open the backup branch or restore the desired files from the baseline in a new commit. Local offline recovery copies are `/workspace/work/goldentime/transport-baseline-v11.bundle` and `transport-baseline-v11.zip`.
