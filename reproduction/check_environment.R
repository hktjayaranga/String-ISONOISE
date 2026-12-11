# Bounded preflight only. No analysis, package installation or figure generation.
a <- commandArgs(trailingOnly=TRUE)
expected <- read.csv(a[1], stringsAsFactors=FALSE)
required <- c('ggplot2','scales','labeling','RColorBrewer','R6','farver','magrittr','gtable','glue','tibble','pkgconfig','lifecycle','cli','vctrs','withr','pillar','rlang','isoband')
errors <- character()
if(as.character(getRversion()) != '4.4.3') errors <- c(errors, paste('R version mismatch:',getRversion(),'expected 4.4.3'))
for(p in required) {
  if(!requireNamespace(p,quietly=TRUE)) errors <- c(errors,paste('Missing package:',p))
  else {
    actual <- as.character(packageVersion(p)); want <- expected$Version[expected$Package==p]
    if(length(want)!=1 || package_version(actual)!=package_version(want)) errors <- c(errors,paste('Package version mismatch:',p,actual,'expected',want))
    cat(p, actual,'\n')
  }
}
if(!capabilities('cairo') || !capabilities('png')) errors <- c(errors,'Cairo and PNG graphics support required')
# Exact font rendering still needs Phase 3 visual review across systems.
print(capabilities()); print(grDevices::pdfFonts('sans')); sessionInfo()
if(length(errors)) {writeLines(errors,stderr()); quit(status=2)}
