module github.com/easydev-org/easy-registry/system

go 1.26.5

require (
	github.com/easydev-org/easy-registry/core v0.0.0
	github.com/easydev-org/easy-registry/targets v0.1.2
)

require golang.org/x/sync v0.22.0 // indirect

replace github.com/easydev-org/easy-registry/core => ../core

replace github.com/easydev-org/easy-registry/targets => ../targets
