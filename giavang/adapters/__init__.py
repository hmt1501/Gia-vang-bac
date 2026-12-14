from . import ancarat, doji, giavangorg, phuquy, pnj, world

# Thêm nguồn mới: tạo module có SOURCE, fetch(), parse(), run() rồi thêm vào danh sách này.
ADAPTERS = [pnj, phuquy, ancarat, doji, world, *giavangorg.ADAPTERS]
