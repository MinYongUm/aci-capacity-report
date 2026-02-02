# ============================================
# ACI Capacity Report Tool
# 작성자: [본인 이름]
# 목적: ACI Fabric 용량 및 리소스 사용량 리포트
# ============================================

import requests
import sys
import yaml

# 한글 출력 깨짐 방지 (Windows 환경)
sys.stdout.reconfigure(encoding='utf-8')

# SSL 인증서 경고 메시지 비활성화
requests.packages.urllib3.disable_warnings()


# ============================================
# 설정 파일 로드
# ============================================
def load_config(config_path="config.yaml"):
    """
    config.yaml 파일에서 설정값 로드
    
    Args:
        config_path: 설정 파일 경로
    Returns:
        dict: 설정값 딕셔너리
    """
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


# ============================================
# API 함수 정의
# ============================================

def login(session, config):
    """
    APIC 로그인 함수
    
    Args:
        session: requests.Session 객체
        config: 설정값 딕셔너리
    Returns:
        bool: 로그인 성공 여부
    """
    apic = config["apic"]["host"]
    auth = {
        "aaaUser": {
            "attributes": {
                "name": config["apic"]["username"],
                "pwd": config["apic"]["password"]
            }
        }
    }
    resp = session.post(f"{apic}/api/aaaLogin.json", json=auth, verify=False)
    return resp.ok


def get_tcam_usage(session, config):
    """
    TCAM 사용량 조회
    - eqptcapacityPolUsage5min: Policy CAM 사용량 클래스 (고정값)
    
    Args:
        session: 로그인된 세션 객체
        config: 설정값 딕셔너리
    Returns:
        list: TCAM 사용량 목록
    """
    apic = config["apic"]["host"]
    resp = session.get(f"{apic}/api/class/eqptcapacityPolUsage5min.json", verify=False)
    return resp.json()["imdata"]


def get_vlan_usage(session, config):
    """
    VLAN 사용량 조회
    - eqptcapacityVlanUsage5min: VLAN 사용량 클래스 (고정값)
    
    Args:
        session: 로그인된 세션 객체
        config: 설정값 딕셔너리
    Returns:
        list: VLAN 사용량 목록
    """
    apic = config["apic"]["host"]
    resp = session.get(f"{apic}/api/class/eqptcapacityVlanUsage5min.json", verify=False)
    return resp.json()["imdata"]


def get_endpoint_capacity(session, config):
    """
    Endpoint 용량 조회
    - eqptcapacityL2Usage5min: L2 Endpoint 용량 클래스 (고정값)
    
    Args:
        session: 로그인된 세션 객체
        config: 설정값 딕셔너리
    Returns:
        list: Endpoint 용량 목록
    """
    apic = config["apic"]["host"]
    resp = session.get(f"{apic}/api/class/eqptcapacityL2Usage5min.json", verify=False)
    return resp.json()["imdata"]


def get_multicast_usage(session, config):
    """
    Multicast 용량 조회
    - eqptcapacityMcastUsage5min: Multicast 용량 클래스 (고정값)
    
    Args:
        session: 로그인된 세션 객체
        config: 설정값 딕셔너리
    Returns:
        list: Multicast 용량 목록
    """
    apic = config["apic"]["host"]
    resp = session.get(f"{apic}/api/class/eqptcapacityMcastUsage5min.json", verify=False)
    return resp.json()["imdata"]


def get_fabric_nodes(session, config):
    """
    Fabric 노드 목록 조회
    
    Args:
        session: 로그인된 세션 객체
        config: 설정값 딕셔너리
    Returns:
        dict: 노드 ID -> 노드 이름 매핑
    """
    apic = config["apic"]["host"]
    resp = session.get(f"{apic}/api/class/fabricNode.json", verify=False)
    nodes = resp.json()["imdata"]
    
    node_map = {}
    for node in nodes:
        attr = node["fabricNode"]["attributes"]
        node_id = attr.get("id", "")
        node_name = attr.get("name", "")
        node_map[node_id] = node_name
    
    return node_map


# ============================================
# 분석 함수 정의
# ============================================

def parse_node_from_dn(dn):
    """
    DN에서 노드 ID 추출
    
    Args:
        dn: Distinguished Name 문자열
    Returns:
        str: 노드 ID
    """
    import re
    match = re.search(r'node-(\d+)', dn)
    if match:
        return match.group(1)
    return "unknown"


def analyze_tcam_usage(tcam_data, node_map, threshold=80):
    """
    TCAM 사용량 분석
    
    Args:
        tcam_data: TCAM 사용량 데이터
        node_map: 노드 ID -> 이름 매핑
        threshold: 경고 임계치 (%)
    Returns:
        list: 분석된 TCAM 사용량 목록
    """
    results = []
    
    for item in tcam_data:
        attr = item["eqptcapacityPolUsage5min"]["attributes"]
        dn = attr.get("dn", "")
        node_id = parse_node_from_dn(dn)
        node_name = node_map.get(node_id, node_id)
        
        pol_usage = int(attr.get("polUsageCum", 0))
        pol_cap = int(attr.get("polUsageCapCum", 1))  # 0으로 나누기 방지
        
        if pol_cap > 0:
            usage_pct = round((pol_usage / pol_cap) * 100, 1)
        else:
            usage_pct = 0
        
        results.append({
            "node_id": node_id,
            "node_name": node_name,
            "used": pol_usage,
            "capacity": pol_cap,
            "usage_pct": usage_pct,
            "alert": usage_pct >= threshold
        })
    
    # 사용률 높은 순으로 정렬
    results.sort(key=lambda x: x["usage_pct"], reverse=True)
    
    return results


def analyze_vlan_usage(vlan_data, node_map, threshold=80):
    """
    VLAN 사용량 분석
    
    Args:
        vlan_data: VLAN 사용량 데이터
        node_map: 노드 ID -> 이름 매핑
        threshold: 경고 임계치 (%)
    Returns:
        list: 분석된 VLAN 사용량 목록
    """
    results = []
    
    for item in vlan_data:
        attr = item["eqptcapacityVlanUsage5min"]["attributes"]
        dn = attr.get("dn", "")
        node_id = parse_node_from_dn(dn)
        node_name = node_map.get(node_id, node_id)
        
        vlan_usage = int(attr.get("totalUsage", 0))
        vlan_cap = int(attr.get("totalCap", 1))
        
        if vlan_cap > 0:
            usage_pct = round((vlan_usage / vlan_cap) * 100, 1)
        else:
            usage_pct = 0
        
        results.append({
            "node_id": node_id,
            "node_name": node_name,
            "used": vlan_usage,
            "capacity": vlan_cap,
            "usage_pct": usage_pct,
            "alert": usage_pct >= threshold
        })
    
    results.sort(key=lambda x: x["usage_pct"], reverse=True)
    
    return results


def analyze_endpoint_capacity(ep_data, node_map, threshold=80):
    """
    Endpoint 용량 분석
    
    Args:
        ep_data: Endpoint 용량 데이터
        node_map: 노드 ID -> 이름 매핑
        threshold: 경고 임계치 (%)
    Returns:
        list: 분석된 Endpoint 용량 목록
    """
    results = []
    
    for item in ep_data:
        attr = item["eqptcapacityL2Usage5min"]["attributes"]
        dn = attr.get("dn", "")
        node_id = parse_node_from_dn(dn)
        node_name = node_map.get(node_id, node_id)
        
        local_ep = int(attr.get("localEpCum", 0))
        local_cap = int(attr.get("localEpCapCum", 1))
        
        if local_cap > 0:
            usage_pct = round((local_ep / local_cap) * 100, 1)
        else:
            usage_pct = 0
        
        results.append({
            "node_id": node_id,
            "node_name": node_name,
            "used": local_ep,
            "capacity": local_cap,
            "usage_pct": usage_pct,
            "alert": usage_pct >= threshold
        })
    
    results.sort(key=lambda x: x["usage_pct"], reverse=True)
    
    return results


# ============================================
# 출력 함수 정의
# ============================================

def print_capacity_header():
    """
    리포트 헤더 출력
    """
    print("=" * 70)
    print("ACI Capacity Report")
    print("=" * 70)


def print_tcam_usage(tcam_results, limit=15):
    """
    TCAM 사용량 출력
    
    Args:
        tcam_results: 분석된 TCAM 사용량 목록
        limit: 출력 개수 제한
    """
    print("\n" + "=" * 70)
    print("Policy CAM (TCAM) Usage")
    print("=" * 70)
    
    if not tcam_results:
        print("\nNo TCAM data available.")
        return
    
    # 경고 개수
    alerts = [r for r in tcam_results if r["alert"]]
    print(f"\nNodes with High Usage (>=80%): {len(alerts)}")
    
    print(f"\n{'Node':<20} {'Used':<12} {'Capacity':<12} {'Usage %':<10} {'Status':<10}")
    print("-" * 70)
    
    for item in tcam_results[:limit]:
        status = "⚠️ HIGH" if item["alert"] else "OK"
        print(f"{item['node_name']:<20} {item['used']:<12} {item['capacity']:<12} {item['usage_pct']:<10} {status:<10}")
    
    if len(tcam_results) > limit:
        print(f"\n... and {len(tcam_results) - limit} more nodes")


def print_vlan_usage(vlan_results, limit=15):
    """
    VLAN 사용량 출력
    
    Args:
        vlan_results: 분석된 VLAN 사용량 목록
        limit: 출력 개수 제한
    """
    print("\n" + "=" * 70)
    print("VLAN Usage")
    print("=" * 70)
    
    if not vlan_results:
        print("\nNo VLAN data available.")
        return
    
    alerts = [r for r in vlan_results if r["alert"]]
    print(f"\nNodes with High Usage (>=80%): {len(alerts)}")
    
    print(f"\n{'Node':<20} {'Used':<12} {'Capacity':<12} {'Usage %':<10} {'Status':<10}")
    print("-" * 70)
    
    for item in vlan_results[:limit]:
        status = "⚠️ HIGH" if item["alert"] else "OK"
        print(f"{item['node_name']:<20} {item['used']:<12} {item['capacity']:<12} {item['usage_pct']:<10} {status:<10}")
    
    if len(vlan_results) > limit:
        print(f"\n... and {len(vlan_results) - limit} more nodes")


def print_endpoint_capacity(ep_results, limit=15):
    """
    Endpoint 용량 출력
    
    Args:
        ep_results: 분석된 Endpoint 용량 목록
        limit: 출력 개수 제한
    """
    print("\n" + "=" * 70)
    print("Endpoint Capacity (L2)")
    print("=" * 70)
    
    if not ep_results:
        print("\nNo Endpoint data available.")
        return
    
    alerts = [r for r in ep_results if r["alert"]]
    print(f"\nNodes with High Usage (>=80%): {len(alerts)}")
    
    print(f"\n{'Node':<20} {'Used':<12} {'Capacity':<12} {'Usage %':<10} {'Status':<10}")
    print("-" * 70)
    
    for item in ep_results[:limit]:
        status = "⚠️ HIGH" if item["alert"] else "OK"
        print(f"{item['node_name']:<20} {item['used']:<12} {item['capacity']:<12} {item['usage_pct']:<10} {status:<10}")
    
    if len(ep_results) > limit:
        print(f"\n... and {len(ep_results) - limit} more nodes")


def print_capacity_summary(tcam_results, vlan_results, ep_results):
    """
    용량 요약 출력
    
    Args:
        tcam_results: TCAM 사용량 목록
        vlan_results: VLAN 사용량 목록
        ep_results: Endpoint 용량 목록
    """
    tcam_alerts = len([r for r in tcam_results if r["alert"]])
    vlan_alerts = len([r for r in vlan_results if r["alert"]])
    ep_alerts = len([r for r in ep_results if r["alert"]])
    
    total_alerts = tcam_alerts + vlan_alerts + ep_alerts
    
    print("\n" + "=" * 70)
    print("Capacity Summary")
    print("=" * 70)
    print(f"\n  TCAM High Usage Nodes:     {tcam_alerts}")
    print(f"  VLAN High Usage Nodes:     {vlan_alerts}")
    print(f"  Endpoint High Usage Nodes: {ep_alerts}")
    print(f"\n  Total Alerts: {total_alerts}")
    
    if total_alerts > 0:
        print("\n  ⚠️  Action Required: Review nodes with usage >= 80%")
    else:
        print("\n  ✅ All capacity metrics are within normal range.")
    
    print("\n" + "=" * 70)


# ============================================
# 메인 실행부
# ============================================
if __name__ == "__main__":
    # 설정 파일 로드
    config = load_config()
    
    # 세션 생성
    session = requests.Session()
    
    # 로그인 시도
    if login(session, config):
        print("Login Success\n")
        
        # 노드 매핑 조회
        node_map = get_fabric_nodes(session, config)
        
        # 헤더 출력
        print_capacity_header()
        
        # 1. TCAM 사용량 조회 및 분석
        tcam_data = get_tcam_usage(session, config)
        tcam_results = analyze_tcam_usage(tcam_data, node_map)
        print_tcam_usage(tcam_results)
        
        # 2. VLAN 사용량 조회 및 분석
        vlan_data = get_vlan_usage(session, config)
        vlan_results = analyze_vlan_usage(vlan_data, node_map)
        print_vlan_usage(vlan_results)
        
        # 3. Endpoint 용량 조회 및 분석
        ep_data = get_endpoint_capacity(session, config)
        ep_results = analyze_endpoint_capacity(ep_data, node_map)
        print_endpoint_capacity(ep_results)
        
        # 4. 요약 출력
        print_capacity_summary(tcam_results, vlan_results, ep_results)
        
    else:
        print("Login Failed")