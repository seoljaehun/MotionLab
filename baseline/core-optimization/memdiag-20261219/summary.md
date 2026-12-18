# 메모리 진단 `memdiag-20261219` (판정에 쓰지 않음)

- 워커 3개/비교군, 요청 150회, 25회마다 gc.collect + malloc_trim(0) 뒤 기록
- rss: trim 뒤 RSS, malloc: mallinfo2 uordblks+hblkhd(할당기가 내주고 아직 해제되지 않은 양), blocks: CPython 할당 블록 수, objects: gc 추적 객체 수

## W-K-BOX

| 비교군·워커 | rss_kb 0→끝 | malloc_in_use_kb 0→끝 | py_blocks 0→끝 | gc_objects 0→끝 |
|---|---|---|---|---|
| base trace | 144.5→160.8 | 79.1→80.1 | 177786→305486 | 52392→52396 |
| base w1 | 121.9→133.1 | 67.4→67.5 | 177872→178441 | 52392→52393 |
| base w2 | 128.0→132.0 | 67.4→67.5 | 177777→178429 | 52392→52393 |
| base w3 | 121.8→131.7 | 67.4→67.5 | 177877→178431 | 52392→52393 |
| candidate trace | 139.9→158.9 | 79.1→80.1 | 177794→305462 | 52399→52403 |
| candidate w1 | 127.9→132.1 | 67.4→67.5 | 177800→178436 | 52399→52400 |
| candidate w2 | 123.4→131.9 | 67.4→67.4 | 177742→178470 | 52399→52400 |
| candidate w3 | 127.7→131.5 | 67.4→67.4 | 177749→178461 | 52399→52400 |

객체 타입 수 차이(후보 − base, tracemalloc 워커 끝):

- builtins.function: +8

할당 위치별 크기 차이 KB(후보 − base, 상위 40 위치 기준):

- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/site-packages/numpy/_core/fromnumeric.py:1870: -14.0
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/dataclasses.py:541: +11.7
- <frozen importlib._bootstrap>:491: +7.7

후보 워커의 첫 기록 이후 증가 상위:

- <frozen importlib._bootstrap>:491: -6.6 KB (-130)
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/pathlib/__init__.py:771: +2.4 KB (+44)
- <src>/core/motionlab_core/model.py:81: +2.3 KB (+28)
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/site-packages/numpy/_core/fromnumeric.py:1870: +2.1 KB (+45)
- <src>/core/motionlab_core/recording.py:231: +1.8 KB (+36)
- <src>/core/motionlab_core/validation.py:59: +1.2 KB (+25)
- <src>/core/motionlab_core/scene.py:261: +1.0 KB (+11)
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/subprocess.py:1036: +0.9 KB (+16)

## W-K-EDGE

| 비교군·워커 | rss_kb 0→끝 | malloc_in_use_kb 0→끝 | py_blocks 0→끝 | gc_objects 0→끝 |
|---|---|---|---|---|
| base trace | 139.3→155.8 | 79.1→80.1 | 177803→305505 | 52392→52396 |
| base w1 | 127.1→132.1 | 67.4→67.5 | 177861→178374 | 52392→52393 |
| base w2 | 122.7→131.9 | 67.4→67.5 | 177709→178321 | 52392→52393 |
| base w3 | 128.5→132.0 | 67.4→67.5 | 177726→178425 | 52392→52393 |
| candidate trace | 138.4→153.1 | 79.1→80.0 | 177813→305528 | 52399→52403 |
| candidate w1 | 126.3→129.7 | 67.4→67.5 | 177842→178516 | 52399→52400 |
| candidate w2 | 126.9→130.3 | 67.4→67.5 | 177814→178469 | 52399→52400 |
| candidate w3 | 126.5→131.9 | 67.4→67.5 | 177864→178507 | 52399→52400 |

객체 타입 수 차이(후보 − base, tracemalloc 워커 끝):

- builtins.function: +8
- builtins.tuple: -4

할당 위치별 크기 차이 KB(후보 − base, 상위 40 위치 기준):

- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/site-packages/numpy/_core/fromnumeric.py:1870: -12.2
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/pathlib/__init__.py:771: +11.7
- <frozen importlib._bootstrap>:491: +10.0

후보 워커의 첫 기록 이후 증가 상위:

- <frozen importlib._bootstrap>:491: -5.3 KB (-106)
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/pathlib/__init__.py:771: +2.9 KB (+52)
- <src>/core/motionlab_core/model.py:81: +1.7 KB (+23)
- <src>/core/motionlab_core/validation.py:59: +1.4 KB (+29)
- <src>/core/motionlab_core/recording.py:231: +1.3 KB (+26)
- <src>/core/motionlab_core/model.py:89: +1.3 KB (+15)
- <src>/core/motionlab_core/scene.py:237: +1.0 KB (+11)
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/subprocess.py:1036: +0.8 KB (+14)

## W-K-FREE

| 비교군·워커 | rss_kb 0→끝 | malloc_in_use_kb 0→끝 | py_blocks 0→끝 | gc_objects 0→끝 |
|---|---|---|---|---|
| base trace | 144.6→160.2 | 78.8→79.8 | 177719→305385 | 52392→52396 |
| base w1 | 127.7→129.9 | 67.4→67.4 | 177708→178387 | 52392→52393 |
| base w2 | 127.6→131.8 | 67.4→67.4 | 177743→178386 | 52392→52393 |
| base w3 | 127.7→135.4 | 67.4→67.5 | 177753→178362 | 52392→52393 |
| candidate trace | 140.5→153.5 | 78.8→79.8 | 177732→305299 | 52399→52403 |
| candidate w1 | 130.9→131.4 | 67.4→67.4 | 177837→178463 | 52399→52400 |
| candidate w2 | 127.7→131.0 | 67.4→67.5 | 177787→178477 | 52399→52400 |
| candidate w3 | 122.9→130.1 | 67.4→67.5 | 177785→178455 | 52399→52400 |

객체 타입 수 차이(후보 − base, tracemalloc 워커 끝):

- builtins.tuple: -36
- builtins.function: +8

할당 위치별 크기 차이 KB(후보 − base, 상위 40 위치 기준):

- <frozen importlib._bootstrap>:491: +7.3

후보 워커의 첫 기록 이후 증가 상위:

- <frozen importlib._bootstrap>:491: -5.1 KB (-100)
- /home/seolj/miniforge3/envs/motionlab/lib/python3.14/pathlib/__init__.py:771: +3.2 KB (+57)
- <src>/core/motionlab_core/model.py:89: +1.9 KB (+20)
- <src>/core/motionlab_core/recording.py:231: +1.6 KB (+32)
- <src>/core/motionlab_core/recording.py:141: +1.3 KB (+26)
- <src>/core/motionlab_core/model.py:81: +1.3 KB (+13)
- <src>/core/motionlab_core/scene.py:237: +1.2 KB (+14)
- <src>/core/motionlab_core/model.py:52: +0.9 KB (+18)

