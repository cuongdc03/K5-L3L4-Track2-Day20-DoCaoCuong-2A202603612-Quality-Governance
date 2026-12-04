package orders_authz

import rego.v1

# Từ chối mặc định: chỉ cho phép khi reason cuối cùng là ALLOW_REGION.
default allow := false

# Principal tin cậy phải tồn tại và khớp danh tính trong request.
known if {
    input.principal.principal_id == input.request.principal_id
}

# Thứ tự reason giống PDP Python: UNKNOWN_PRINCIPAL, ROLE_DENIED, ACTION_DENIED,
# RESOURCE_DENIED, REGION_DENIED, ALLOW_REGION.
reason := "UNKNOWN_PRINCIPAL" if {
    not known
} else := "ROLE_DENIED" if {
    input.principal.role != "agent"
} else := "ACTION_DENIED" if {
    input.request.action != "read"
} else := "RESOURCE_DENIED" if {
    input.request.resource != "orders_agent"
} else := "REGION_DENIED" if {
    not region_granted
} else := "ALLOW_REGION"

# Vùng được cấp lấy từ registry (principal), không lấy từ request tự khai.
region_granted if {
    is_string(input.principal.region)
    input.principal.region != ""
    input.request.region == input.principal.region
}

allow if {
    reason == "ALLOW_REGION"
}

# Chỉ lộ vùng của principal khi cho phép.
region := input.principal.region if {
    allow
}
