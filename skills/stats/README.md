# stats

Mac의 CPU·RAM·SSD 사용률을 한국어 요약과 % 게이지로 확인합니다. Orca에서는 인라인 대시보드와 실행 중 작업 제목도 보여 줍니다. macOS와 Python 3.9 이상이 필요하며 외부 Python 패키지는 필요하지 않습니다.

## 설치

저장소를 클론한 폴더에서 환경에 맞는 명령 하나를 실행하세요.

```bash
git clone https://github.com/sungwooHa/agent-toolkit.git
cd agent-toolkit
./install.sh --agent codex stats
# Claude Code
./install.sh --agent claude stats
# Orca: BOT_HOME을 선택한 봇 홈으로 지정 (bot.json과 skills/ 필요)
./install.sh --agent orca stats
```

Codex와 Claude는 기본적으로 클론에 연결하므로 클론을 유지하세요. Claude에서는 `--copy`로 복사할 수 있습니다. Orca는 독립 복사하며 기존 설치를 덮어쓰지 않습니다.

## 호출

- Codex 새 대화: `$stats Mac 리소스와 진행 중 작업을 보여 줘.`
- Claude Code 새 대화: `/stats`
- Orca 설치한 봇의 새 대화: `/stats` 또는 `stats 스킬로 리소스 상태를 보여 줘.`
- 직접 실행: `python3 skills/stats/stats.py --text`

`ORCA_CHAT_SCRATCH_DIR`이 유효하면 HTML 스냅샷을 생성하고 `VISUAL_FILE`을 출력합니다. `--text`는 HTML 생성을 생략합니다. 자동 갱신 화면은 아니며 다시 호출하면 새 측정값을 수집합니다. Orca가 없어도 텍스트 요약을 사용할 수 있습니다. Orca 실행 파일은 PATH 또는 `ORCA_CLI_COMMAND`에서 찾습니다. Docker와 fwt도 PATH에서 찾으며 선택 사항입니다.

RAM은 앱·와이어·압축 메모리 합계의 추정값이며 GiB를 GB로 표시합니다. SSD는 Data 볼륨(없으면 루트)의 파일시스템 용량으로, APFS 공유 공간이나 예약 공간 때문에 macOS 저장 공간 화면과 다를 수 있습니다. 상태 판정은 사용률·메모리 압박·스왑·디스크 여유에 따른 참고치입니다. 실행 중 작업에는 동시 실행 상한을 가정하지 않습니다.

실행 결과에는 로컬 작업 제목과 프로세스·컨테이너 이름이 포함될 수 있습니다. 측정 결과와 HTML은 공개 커밋·PR에 넣지 마세요. 선택 도구 조회 실패와 결과 없음이 일부 보조 항목에서 같은 빈 목록으로 보일 수 있습니다. CPU·RAM 측정 실패는 오류로 종료하고 Orca 작업 조회 실패는 조회 불가로 표시합니다.
