#!/usr/bin/env bash
# Summarize definitions separately from dynamic references. A stripped
# symbol table or an empty sample cannot establish licensing clearance.
set -euo pipefail
so=$(mktemp)
trap 'rm -f "$so"' EXIT
tar -xOzf /stage/src/contrib/CytoML_2.18.3.tar.gz CytoML/libs/CytoML.so > "$so"
sha256sum "$so"
readelf --wide --dynamic "$so"
readelf --wide --dyn-syms --demangle "$so" | awk '/pb::|google::protobuf::|GatingSet[._]proto/ { if (++n <= 10) print substr($0,1,300) } END { print "Dynamic matches", n+0 }'
cd /opt/stimgate/library
find -L cytolib RProtoBufLib -type f \( -name '*.proto' -o -name '*.pb.h' -o -name '*.a' -o -name '*.so' \) -exec sha256sum {} +
for object in "$so" cytolib/lib/libcytolib.a; do
  for mode in --defined-only --undefined-only; do
    echo "nm -C $mode $object"
    nm -C "$mode" "$object" | awk '
      /pb::|google::protobuf::|GatingSet[._]proto|GatingSet[.]pb/ {
        if (++matches <= 15) print substr($0, 1, 300)
        if (/pb::/) ++pb
        if (/google::protobuf::/) ++protobuf
        if (/GatingSet/) ++gating
      }
      END { print "matched", matches+0, "pb::", pb+0, "google::protobuf::", protobuf+0, "GatingSet", gating+0 }'
  done
done
