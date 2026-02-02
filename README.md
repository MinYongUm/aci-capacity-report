# ACI Capacity Report

Cisco ACI Fabric 용량 및 리소스 사용량을 리포트하는 Python 도구입니다.

## 기능

- Policy CAM (TCAM) 사용량 조회
- VLAN 사용량 조회
- Endpoint 용량 조회
- 노드별 사용률 분석
- 임계치(80%) 초과 알림

## 설치
```
pip install -r requirements.txt
```

## 사용법

1. `config.yaml.example`을 `config.yaml`로 복사
2. APIC 정보 수정
3. 실행: `python capacity_report.py`

## 출력 예시
```
======================================================================
ACI Capacity Report
======================================================================

======================================================================
Policy CAM (TCAM) Usage
======================================================================

Nodes with High Usage (>=80%): 0

Node                 Used         Capacity     Usage %    Status
----------------------------------------------------------------------
Leaf101              240          65536        0.4        OK
Leaf102              237          65536        0.4        OK

======================================================================
Capacity Summary
======================================================================

  TCAM High Usage Nodes:     0
  VLAN High Usage Nodes:     0
  Endpoint High Usage Nodes: 0

  Total Alerts: 0

  ✅ All capacity metrics are within normal range.

======================================================================
```

## 환경

- Python 3.12.2
- Cisco ACI APIC