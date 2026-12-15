# Windows 실환경 확인 (T005)

2026-12-15에 Ubuntu WSL2에서 테스트 서버를 시작하고 Windows PowerShell에서 기존 venv의 Python으로 창을 실행했다. 두 프로세스의 종료 코드는 0이었다.

| 항목 | 결과 |
| --- | --- |
| OS | Ubuntu 24.04.5 LTS (WSL2), Windows 11 10.0.26300 |
| Python 및 공통 패키지 | Python 3.14.8, MuJoCo 3.17.0, NumPy 2.4.6 |
| Windows 패키지 | PySide6 6.12.0, PyOpenGL 3.1.10 |
| GPU 및 OpenGL | Intel(R) UHD Graphics, OpenGL 4.6.0 Build 31.0.101.1999 |
| 연결 및 모델 | TCP `127.0.0.1`에서 프로토콜 1로 연결. 기본 MJB 36,470,084바이트의 SHA-256을 검증하고 메모리에서 읽음. 로봇 관절, 바닥, 베이스 원통을 확인함 |
| 창 설정 | `QOpenGLWindow`, 1280×720 논리 픽셀, 그림자·바닥 반사 끔, MSAA 2배 요청 |
| 화면 갱신 | 프레임마다 관절각을 바꿔 그린 뒤 버퍼 교환 계측. 10.014초에 476회, 평균 **47.54 Hz**로 FR-013의 20 Hz 이상 기준 통과. 프레임버퍼 픽셀 변화 확인 |
| 종료 | 창 닫기 및 렌더링 자원 해제 후 서버가 `bye(APP_CLOSED)`를 받고 종료 |

## 재현

저장소 루트의 Ubuntu에서 `PYTHONPATH=core /home/seolj/miniforge3/envs/motionlab/bin/python tests/windows/environment_server.py`를 실행해 포트를 받는다. Windows PowerShell에서 다음을 실행한다.

```powershell
& 'C:\Workspace\Environments\robot-control-playground-viewer\.venv\Scripts\python.exe' '\\wsl.localhost\Ubuntu-24.04\home\seolj\Workspace\projects\MotionLab\tests\windows\win_environment.py' <port>
```

초기 OpenGL 3.3 프로필 요청으로는 기본 창에서 `ARB_framebuffer_object required` 오류가 발생했다. 당시 오프스크린 대안에서는 화면 버퍼 교환이 기록되지 않았다. OpenGL 2.1 및 호환 함수 사용을 명시하자 드라이버가 OpenGL 4.6 컨텍스트를 제공했고 기본 창이 통과했다.
