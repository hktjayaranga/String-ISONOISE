#!/usr/bin/env Rscript
args <- commandArgs(trailingOnly=TRUE)
root <- normalizePath(if(length(args)) args[1] else "analysis/final-dissertation")
suppressPackageStartupMessages(library(ggplot2))
options(stringsAsFactors=FALSE, scipen=8)
Sys.setenv(TZ="Asia/Colombo")
read_data <- function(name) read.csv(file.path(root,"data",name), na.strings="", check.names=FALSE)
save_table <- function(x,name,folder="tables") write.csv(x,file.path(root,folder,paste0(name,".csv")),row.names=FALSE,na="")
truth <- function(x) as.character(x) %in% c("True","TRUE")
u <- read_data("units.csv"); d <- read_data("detection.csv"); cnd <- read_data("conditions.csv"); p <- read_data("paired_differences.csv")
u$verified <- truth(u$verified);u$prospective <- truth(u$prospective);u$configuration_representative <- truth(u$configuration_representative)
stopifnot(nrow(u)==8550, sum(u$verified)==8347, nrow(cnd)==33388)
metric_rows <- list()
add <- function(ids,metric,value) metric_rows[[length(metric_rows)+1]] <<- data.frame(unit_id=ids,metric=metric,value=as.numeric(value))
for(direction in unique(d$direction)) for(m in c("precision","recall","f1","tp","fp","fn","support","predicted_count")) {
  z <- d[d$direction==direction,];add(z$unit_id,paste("rq2",direction,m,sep="."),z[[m]])
}
for(cond in c("NC","RND","SISON","FULL")) {
  z <- cnd[cnd$condition==cond,]
  for(m in c("accuracy","fail_precision","fail_recall","fail_f1","pass_precision","pass_recall","pass_f1","corrected_noisy","actual_queries","corrected_per_query","condition_seconds"))
    add(z$unit_id,paste("condition",cond,m,sep="."),z[[m]])
}
for(contrast in unique(p$contrast)) for(m in c("accuracy","fail_precision","fail_recall","fail_f1","pass_precision","pass_recall","pass_f1","corrected_noisy","corrected_per_query")) {
  z <- p[p$contrast==contrast,];add(z$unit_id,paste("delta",contrast,m,sep="."),z[[m]])
}
add(u$unit_id[u$verified],"runtime.worker_seconds",u$worker_seconds[u$verified])
L <- merge(do.call(rbind,metric_rows),u[c("unit_id","subject_id","configuration","family","rate","seed","prospective","configuration_representative","environment_sha256")],by="unit_id",sort=FALSE)
rm(metric_rows);gc(FALSE)
mean_defined <- function(x) if(all(is.na(x))) NA_real_ else mean(x,na.rm=TRUE)
stats <- function(x) {x<-x[!is.na(x)];c(n=length(x),mean=if(length(x))mean(x) else NA_real_,sample_sd=if(length(x)>1)sd(x) else NA_real_,median=if(length(x))median(x) else NA_real_,min=if(length(x))min(x) else NA_real_,max=if(length(x))max(x) else NA_real_)}
group_stats <- function(df,keys,value="value") {
  ix <- split(seq_len(nrow(df)),do.call(paste,c(df[keys],sep="\034")))
  do.call(rbind,lapply(ix,function(i)cbind(df[i[1],keys,drop=FALSE],as.data.frame(as.list(stats(df[[value]][i]))))))
}
populations <- list(combined_all_subjects=rep(TRUE,nrow(u)),prospective_all_subjects=u$prospective,combined_representative=u$configuration_representative,prospective_representative=u$prospective & u$configuration_representative)
subject_tables<-list();config_tables<-list();family_tables<-list();overall_tables<-list();denom_tables<-list()
for(pop in names(populations)) {
  planned <- u[populations[[pop]],];z <- L[L$unit_id %in% planned$unit_id,]
  ss <- group_stats(z,c("subject_id","configuration","family","rate","metric"))
  plan <- aggregate(unit_id~subject_id+configuration+family+rate,planned,length);names(plan)[5]<-"planned_seeds"
  scaffold <- merge(plan,data.frame(metric=unique(L$metric)),by=NULL)
  ss <- merge(scaffold,ss,all.x=TRUE,sort=FALSE);ss$n[is.na(ss$n)]<-0;ss$population<-pop
  subject_tables[[pop]]<-ss
  cs <- group_stats(ss,c("configuration","family","rate","metric"),"mean")
  names(cs)[names(cs)=="n"]<-"defined_subjects";names(cs)[names(cs)=="mean"]<-"value"
  seedn<-aggregate(n~configuration+family+rate+metric,ss,sum);names(seedn)[5]<-"defined_seeds"
  plann<-aggregate(planned_seeds~configuration+family+rate+metric,ss,sum)
  cs<-merge(merge(cs,seedn),plann);cs$population<-pop;config_tables[[pop]]<-cs
  fs <- group_stats(cs,c("family","rate","metric"))
  names(fs)[names(fs)=="n"]<-"defined_configurations"
  pg<-aggregate(configuration~family+rate+metric,cs,length);names(pg)[4]<-"planned_configurations"
  sn<-aggregate(defined_seeds~family+rate+metric,cs,sum);pn<-aggregate(planned_seeds~family+rate+metric,cs,sum)
  fs<-Reduce(function(a,b)merge(a,b),list(fs,pg,sn,pn));fs$population<-pop;fs$full_roster_defined<-fs$defined_configurations==fs$planned_configurations;family_tables[[pop]]<-fs
  os<-group_stats(cs,c("rate","metric"));os$aggregation<-"equal_configuration"
  of<-group_stats(fs,c("rate","metric"),"mean");of$aggregation<-"equal_family"
  os<-rbind(os,of);os$population<-pop;overall_tables[[pop]]<-os
  dn<-aggregate(unit_id~family+rate+ledger_status,planned,length);names(dn)[4]<-"units";dn$population<-pop;denom_tables[[pop]]<-dn
  message("Summarized ",pop)
}
S<-do.call(rbind,subject_tables);C<-do.call(rbind,config_tables);F<-do.call(rbind,family_tables);O<-do.call(rbind,overall_tables)
save_table(S,"subject_rate_metric_summary");save_table(C,"configuration_rate_metric_summary");save_table(F,"family_metric_summary");save_table(O,"overall_metric_summary");save_table(do.call(rbind,denom_tables),"population_coverage")
# Metric-specific denominators and environment epochs remain visible.
save_table(group_stats(L,c("metric","rate","family")),"defined_seed_denominators")
save_table(group_stats(L,c("environment_sha256","metric","rate")),"environment_epoch_summary")
fail<-u[!u$verified,];ft<-aggregate(unit_id~family+rate+ledger_status+failure_class,fail,length);names(ft)[5]<-"units";save_table(ft,"failure_classifications")
partial<-aggregate(cbind(partial_SISON_started,partial_SISON_returned,partial_RND_started,partial_RND_returned)~family+rate+ledger_status,fail,sum);save_table(partial,"incomplete_query_effort")
cov<-aggregate(unit_id~family+rate+ledger_status,u,length);names(cov)[4]<-"units";save_table(cov,"coverage")
runtime<-group_stats(u[!is.na(u$worker_seconds),],c("family","ledger_status"),"worker_seconds");save_table(runtime,"runtime_complete_and_incomplete")
outcomes<-list()
for(m in c("corrected_noisy","corrected_per_query","accuracy","fail_precision","fail_recall","fail_f1","pass_precision","pass_recall","pass_f1")) {
  z<-merge(p[c("unit_id","contrast",paste0(m,"_outcome"))],u[c("unit_id","family","rate","prospective","configuration_representative")]);names(z)[3]<-"outcome"
  for(pop in names(populations)) {
    zz<-z[z$unit_id %in% u$unit_id[populations[[pop]]],]
    t<-aggregate(unit_id~contrast+family+rate+outcome,zz,length);names(t)[5]<-"units";t$metric<-m;t$population<-pop;outcomes[[length(outcomes)+1]]<-t
  }
}
outcomes<-do.call(rbind,outcomes);save_table(outcomes,"paired_gains_ties_regressions")
rq1<-read_data("rq1_pairs.csv");rq1$complete<-truth(rq1$complete)
rq1s<-group_stats(rq1,c("study","subject","alias","family","rate"),"delta")
rq1p<-aggregate(seed~study+subject+alias+family+rate,rq1,length);names(rq1p)[6]<-"planned_pairs"
rq1s<-merge(rq1s,rq1p);rq1s$missing_pairs<-rq1s$planned_pairs-rq1s$n
rq1s$missing_bound_low<-(ifelse(is.na(rq1s$mean),0,rq1s$mean)*rq1s$n-rq1s$missing_pairs)/rq1s$planned_pairs
rq1s$missing_bound_high<-(ifelse(is.na(rq1s$mean),0,rq1s$mean)*rq1s$n+rq1s$missing_pairs)/rq1s$planned_pairs
save_table(rq1s,"rq1_paired_summary")
stopifnot(sum(rq1$complete[rq1$study=="seven"])==221,sum(rq1$complete[rq1$study=="ivp"])==88)

# Inherited secondary reporting is isolated from L, C, F, O and all primary plots.
membership<-read_data("secondary_panel_membership.csv")
stopifnot(nrow(membership)==810,!anyDuplicated(membership$unit_id))
panel<-u[match(membership$unit_id,u$unit_id),]
views<-list(inherited_810=rep(TRUE,810),historical_first=membership$earlier_authorization_classification=="HISTORICAL_FIRST",historical12=membership$earlier_authorization_classification=="HISTORICAL12",earlier_prospective=membership$earlier_authorization_classification=="EARLIER_PROSPECTIVE",full_grid_reused=membership$full_grid_authorization_classification=="REUSED_VERIFIED",later_reused49=membership$reuse_origin=="LATER49",full_grid_prospective=membership$full_grid_authorization_classification=="FULL_GRID_PROSPECTIVE",prior_interrupted=membership$full_grid_authorization_classification=="PRIOR_INTERRUPTED_UNRESOLVED",prior_timeout=membership$full_grid_authorization_classification=="PRIOR_TERMINAL_TIMEOUT",original_matched36=membership$matched_stratum=="ORIGINAL_MATCHED_36",census_complement=membership$matched_stratum=="CONFIGURATION_CENSUS_COMPLEMENT")
extra<-list()
for(cond in c("NC","RND","SISON","FULL")) {
  zz<-cnd[cnd$condition==cond,]
  for(m in c("confirmed_noisy","validation_count",paste0(rep(c("pass","fail"),each=5),"_",rep(c("tp","fp","fn","support","predicted_count"),2))))
    extra[[length(extra)+1]]<-data.frame(unit_id=zz$unit_id,metric=paste("condition",cond,m,sep="."),value=as.numeric(zz[[m]]))
}
phases<-read_data("phase_runtime.csv")
extra[[length(extra)+1]]<-data.frame(unit_id=phases$unit_id,metric=paste0("runtime.phase.",phases$phase),value=phases$seconds)
extra<-merge(do.call(rbind,extra),u[c("unit_id","subject_id","configuration","family","rate","seed","prospective","configuration_representative","environment_sha256")],by="unit_id",sort=FALSE)
LS<-rbind(L,extra[names(L)]);LS<-LS[LS$unit_id %in% panel$unit_id,]
secondary_metrics<-unique(LS$metric)
scs<-list();sfs<-list();sos<-list();scov<-list();spairs<-list()
for(view in names(views)) {
  planned<-panel[views[[view]],];ids<-planned$unit_id;zz<-LS[LS$unit_id %in% ids,]
  keys<-c("configuration","family","rate","metric")
  plan<-aggregate(unit_id~configuration+family+rate,planned,length);names(plan)[4]<-"planned_seeds"
  complete<-aggregate(verified~configuration+family+rate,planned,sum);names(complete)[4]<-"complete_pairs"
  scaffold<-merge(merge(plan,complete),data.frame(metric=secondary_metrics),by=NULL)
  cs<-group_stats(zz,keys)
  if(is.null(cs)) {
    cs<-scaffold;cs$n<-0
    for(k in c("mean","sample_sd","median","min","max"))cs[[k]]<-NA_real_
  } else {cs<-merge(scaffold,cs,all.x=TRUE,sort=FALSE);cs$n[is.na(cs$n)]<-0}
  names(cs)[names(cs)=="n"]<-"defined_seeds";names(cs)[names(cs)=="mean"]<-"value"
  cs$attempted_seeds<-cs$planned_seeds # Every panel ID has a final attempted/terminal disposition.
  cs$undefined_complete<-cs$complete_pairs-cs$defined_seeds;cs$excluded_seeds<-cs$planned_seeds-cs$complete_pairs
  stopifnot(all(cs$undefined_complete>=0))
  cs$population<-view;scs[[view]]<-cs
  denoms<-c("planned_seeds","attempted_seeds","complete_pairs","defined_seeds","undefined_complete","excluded_seeds")
  fs<-group_stats(cs,c("family","rate","metric"));names(fs)[names(fs)=="n"]<-"defined_configurations"
  pg<-aggregate(configuration~family+rate+metric,cs,length);names(pg)[4]<-"planned_configurations"
  ds<-aggregate(cs[denoms],cs[c("family","rate","metric")],sum)
  fs<-Reduce(function(a,b)merge(a,b),list(fs,pg,ds));fs$full_roster_defined<-fs$defined_configurations==fs$planned_configurations;fs$population<-view;sfs[[view]]<-fs
  os<-group_stats(cs,c("rate","metric"));os$aggregation<-"equal_configuration"
  of<-group_stats(fs,c("rate","metric"),"mean");of$aggregation<-"equal_family"
  os<-rbind(os,of)
  pg<-aggregate(configuration~rate+metric,cs,length);names(pg)[3]<-"planned_configurations"
  pf<-aggregate(family~rate+metric,fs,length);names(pf)[3]<-"planned_families"
  ds<-aggregate(cs[denoms],cs[c("rate","metric")],sum)
  os<-Reduce(function(a,b)merge(a,b),list(os,pg,pf,ds));os$population<-view;sos[[view]]<-os
  cc<-membership[views[[view]],];cc$environment_sha256[is.na(cc$environment_sha256)]<-"UNAVAILABLE"
  cc<-aggregate(unit_id~family+rate+ledger_status+earlier_authorization_classification+full_grid_authorization_classification+reuse_origin+matched_stratum+environment_sha256,cc,length)
  names(cc)[ncol(cc)]<-"units";cc$population<-view;scov[[view]]<-cc
  for(m in c("corrected_noisy","corrected_per_query","accuracy","fail_precision","fail_recall","fail_f1","pass_precision","pass_recall","pass_f1")) {
    pp<-p[p$unit_id %in% ids,c("unit_id","contrast",paste0(m,"_outcome"))]
    if(!nrow(pp))next
    names(pp)[3]<-"outcome";pp<-merge(pp,planned[c("unit_id","family","rate")])
    pp<-aggregate(unit_id~contrast+family+rate+outcome,pp,length);names(pp)[5]<-"units";pp$metric<-m;pp$population<-view;spairs[[length(spairs)+1]]<-pp
  }
}
save_table(do.call(rbind,scs),"secondary_configuration_summary")
save_table(do.call(rbind,sfs),"secondary_family_summary")
save_table(do.call(rbind,sos),"secondary_overall_summary")
save_table(do.call(rbind,scov),"secondary_coverage")
save_table(do.call(rbind,spairs),"secondary_paired_outcomes")

# Publication graphics: each point in RQ2-RQ4 box plots is a configuration mean
# over defined seeds at a fixed requested rate. Primary plots use prospective
# lexical configuration representatives. No predictions are pooled as subjects.
theme_set(theme_bw(base_size=11,base_family="sans")+theme(panel.grid.minor=element_blank(),panel.grid.major.x=element_blank(),strip.background=element_rect(fill="grey94"),legend.position="bottom",plot.title=element_text(face="bold",size=12),plot.subtitle=element_text(size=9),plot.caption=element_text(size=8,hjust=0),axis.text=element_text(colour="black")))
palette<-c(NC="#eeeeee",RND="#bbbbbb",SISON="#777777",FULL="#333333")
pretty <- c(actual_queries="Actual trusted queries",corrected_noisy="Corrected noisy labels",corrected_per_query="Corrections per query",accuracy="Accuracy",fail_precision="FAIL precision",fail_recall="FAIL recall",fail_f1="FAIL F1",pass_precision="PASS precision",pass_recall="PASS recall",pass_f1="PASS F1",precision="Precision",recall="Recall",f1="F1")
pretty_labels <- as_labeller(pretty,default=label_value)
primary<-C[C$population=="prospective_representative",]
primary$noise<-factor(paste0(primary$rate*100,"%"),levels=c("5%","10%","20%"))
manifest<-list()
figure<-function(name,plot,data,caption,width=8,height=4.7) {
  save_table(data,name,"figure_data")
  plot<-plot+labs(caption=caption)
  if(name=="16_computational_runtime") {
    built<-ggplot_build(plot);boxes<-built$data[[1]];layout<-built$layout$layout
    boxes$family<-layout$family[match(boxes$PANEL,layout$PANEL)]
    boxes$condition<-names(palette)[round(as.numeric(boxes$x))]
    boxes$outliers<-vapply(boxes$outliers,function(x)paste(sprintf("%.17g",x),collapse=";"),"")
    save_table(boxes[c("family","condition","ymin","lower","middle","upper","ymax","outliers")],"figure16_box_statistics","validation")
  }
  ggsave(file.path(root,"figures",paste0(name,".pdf")),plot,device=cairo_pdf,width=width,height=height,units="in")
  ggsave(file.path(root,"figures",paste0(name,".png")),plot,device="png",type="cairo",width=width,height=height,units="in",dpi=400,bg="white")
  manifest[[length(manifest)+1]]<<-data.frame(figure=name,caption=caption,width_inches=width,height_inches=height,png_dpi=400,input_rows=nrow(data),input_csv=paste0("figure_data/",name,".csv"))
}
box<-function(z,y="Configuration mean",percent=FALSE) {
  pl<-ggplot(z,aes(noise,value,fill=noise))+geom_boxplot(width=.63,outlier.size=.8,na.rm=TRUE)+scale_fill_grey(start=.85,end=.35)+labs(x="Requested label noise",y=y)+guides(fill="none")
  if(percent)pl<-pl+scale_y_continuous(labels=scales::label_percent(accuracy=1))
  pl
}
cap<-"Prospective lexical configuration representatives; seed means use defined observations only.\nBoxes: median and quartiles; whiskers: 1.5 IQR. Denominators are in the accompanying tables."
seven<-read_data("rq1_seven_completion.csv");seven$arm<-factor(seven$arm,levels=c("CLEAN","NOISY_05","NOISY_10","NOISY_20"))
figure("01_rq1_completion",ggplot(seven,aes(arm,completion_fraction,fill=arm))+geom_col()+geom_text(aes(label=paste0(verified,"/",planned)),vjust=-.3,size=2.7)+facet_wrap(~alias,ncol=3)+scale_fill_grey(start=.9,end=.3)+scale_y_continuous(labels=scales::percent,limits=c(0,1.12),breaks=seq(0,1,.25))+labs(x=NULL,y="Verified completion fraction",title="RQ1: native Grammar2Fix completion")+guides(fill="none")+theme(axis.text.x=element_text(angle=35,hjust=1)),seven,"Seven-configuration RQ1 cohort; original separate historical cells remain excluded from these prospective denominators.",9,7)
q<-rq1[rq1$study=="seven",];q$noise<-factor(paste0(100*q$rate,"%"),levels=c("5%","10%","20%"))
ann<-rq1s[rq1s$study=="seven",];ann$noise<-factor(paste0(100*ann$rate,"%"),levels=c("5%","10%","20%"))
figure("02_rq1_matched_quality",ggplot(q,aes(noise,delta))+geom_hline(yintercept=0,linetype=2,colour="grey50")+geom_boxplot(fill="grey75",na.rm=TRUE)+geom_text(data=ann,aes(x=noise,y=.9,label=paste0(n,"/",planned_pairs)),inherit.aes=FALSE,size=2.6)+facet_wrap(~alias,ncol=3,drop=FALSE)+scale_y_continuous(labels=scales::percent)+coord_cartesian(ylim=c(-1,1))+labs(x="Assigned online noise",y="Noisy minus CLEAN accuracy",title="RQ1: matched complete native-oracle comparisons"),q,"Seven-configuration cohort, 221/624 complete prospective quality pairs. Labels show complete/planned pairs.\nEmpty panels have no eligible comparison; failures are not assigned zero quality.",9,7)
q<-rq1[rq1$study=="ivp",];q$noise<-factor(paste0(100*q$rate,"%"),levels=c("5%","10%","20%"))
figure("03_rq1_ivp_case_study",ggplot(q,aes(noise,delta))+geom_hline(yintercept=0,linetype=2)+geom_boxplot(fill="grey75",na.rm=TRUE)+geom_point(position=position_jitter(width=.06,height=0,seed=17),alpha=.55,size=1,na.rm=TRUE)+scale_y_continuous(labels=scales::percent)+labs(x="Assigned online noise",y="Noisy minus CLEAN accuracy",title="RQ1: separate IVP256 case study"),q,"Separate one-subject source-agreement case study; 88/90 complete pairs. Shared CLEAN references induce dependence.\nTwo failed comparisons remain missing. This study is not pooled with the seven-configuration cohort.")
z<-primary[primary$metric %in% paste0("rq2.OVERALL.",c("precision","recall","f1")),];z$metric<-sub("rq2.OVERALL.","",z$metric,fixed=TRUE)
figure("04_rq2_detection",box(z,percent=TRUE)+facet_wrap(~metric,nrow=1,labeller=labeller(metric=pretty_labels))+labs(title="RQ2: noisy-label detection"),z,cap)
figure("05_rq2_benchmark_detection",box(z,percent=TRUE)+facet_grid(family~metric,labeller=labeller(metric=pretty_labels))+labs(title="RQ2: detection by benchmark family"),z,cap,9,8)
z<-primary[grepl("^rq2\\.(FAIL_TO_PASS|PASS_TO_FAIL)\\.(precision|recall|f1)$",primary$metric),];bits<-strsplit(z$metric,".",fixed=TRUE);z$direction<-vapply(bits,`[`,"",2);z$measure<-vapply(bits,`[`,"",3)
figure("06_rq2_corruption_directions",box(z,percent=TRUE)+facet_grid(direction~measure,labeller=labeller(measure=pretty_labels,direction=as_labeller(c(FAIL_TO_PASS="FAIL to PASS",PASS_TO_FAIL="PASS to FAIL"))))+labs(title="RQ2: direction-specific detection"),z,paste0(cap,"\nAbsent corruption-direction support gives undefined recall/F1."),9,6)
z<-primary[primary$metric %in% c("rq2.OVERALL.tp","rq2.OVERALL.fp","rq2.OVERALL.fn","condition.SISON.corrected_noisy"),];z$metric<-c("True suspicious flips","False suspicious identities","Missed flips","Actually corrected flips")[match(z$metric,c("rq2.OVERALL.tp","rq2.OVERALL.fp","rq2.OVERALL.fn","condition.SISON.corrected_noisy"))]
figure("07_rq2_flagged_and_corrected",box(z,"Mean input count")+facet_wrap(~metric,nrow=1)+labs(title="RQ2: suspicious identities and actual corrections"),z,cap,10,4)
z<-primary[grepl("^condition\\.(SISON|RND)\\.(corrected_noisy|actual_queries|corrected_per_query)$",primary$metric),];bits<-strsplit(z$metric,".",fixed=TRUE);z$condition<-vapply(bits,`[`,"",2);z$measure<-vapply(bits,`[`,"",3)
figure("08_rq3_equal_budget",ggplot(z,aes(noise,value,fill=condition))+geom_boxplot(na.rm=TRUE,outlier.size=.8)+facet_wrap(~measure,scales="free_y",nrow=1,labeller=labeller(measure=pretty_labels))+scale_fill_manual(values=palette)+labs(x="Requested noise",y="Configuration mean",fill="Method",title="RQ3: correction under equal actual query budgets"),z,paste0(cap,"\n82 combined-population zero-query pairs retained; yield remains undefined at zero calls."),10,4.8)
z<-primary[primary$metric %in% c("delta.SISON-RND.corrected_noisy","delta.SISON-RND.corrected_per_query"),];z$metric<-sub("delta.SISON-RND.","",z$metric,fixed=TRUE)
figure("09_rq3_paired_efficiency",box(z,"SISON minus RND")+geom_hline(yintercept=0,linetype=2)+facet_wrap(~metric,scales="free_y",labeller=labeller(metric=pretty_labels))+labs(title="RQ3: paired correction differences"),z,cap)
z<-outcomes[outcomes$population=="prospective_representative" & outcomes$contrast=="SISON-RND" & outcomes$metric %in% c("corrected_noisy","corrected_per_query"),];z$noise<-factor(paste0(z$rate*100,"%"),levels=c("5%","10%","20%"));z<-aggregate(units~noise+metric+outcome,z,sum)
figure("10_rq3_gains_ties_regressions",ggplot(z,aes(noise,units,fill=outcome))+geom_col()+facet_wrap(~metric,labeller=labeller(metric=pretty_labels))+scale_fill_grey(start=.9,end=.25)+labs(x="Requested noise",y="Complete paired units",fill="Paired outcome",title="RQ3: exact paired outcomes"),z,"Prospective configuration representatives; unit counts, not independent-subject counts.\nUndefined yield pairs remain a separate category; exact rational arithmetic determines ties.")
z<-primary[grepl("^condition\\.(NC|RND|SISON|FULL)\\.(accuracy|fail_precision|fail_recall|fail_f1)$",primary$metric),];bits<-strsplit(z$metric,".",fixed=TRUE);z$condition<-factor(vapply(bits,`[`,"",2),levels=names(palette));z$measure<-vapply(bits,`[`,"",3)
figure("11_rq4_predictive_quality",ggplot(z,aes(noise,value,fill=condition))+geom_boxplot(na.rm=TRUE,outlier.size=.6)+facet_wrap(~measure,ncol=2,labeller=labeller(measure=pretty_labels))+scale_fill_manual(values=palette)+scale_y_continuous(labels=scales::percent)+labs(x="Requested noise",y="Configuration mean",fill="Method",title="RQ4: frozen detection-oracle predictive quality"),z,paste0(cap,"\nFULL is an offline clean-label reference, not a performance upper bound."),9,7)
z<-primary[grepl("^condition\\.(NC|RND|SISON|FULL)\\.pass_(precision|recall|f1)$",primary$metric),];bits<-strsplit(z$metric,".",fixed=TRUE);z$condition<-factor(vapply(bits,`[`,"",2),levels=names(palette));z$measure<-vapply(bits,`[`,"",3)
figure("12_rq4_pass_class",ggplot(z,aes(noise,value,fill=condition))+geom_boxplot(na.rm=TRUE,outlier.size=.6)+facet_wrap(~measure,nrow=1,labeller=labeller(measure=pretty_labels))+scale_fill_manual(values=palette)+scale_y_continuous(labels=scales::percent)+labs(x="Requested noise",y="Configuration mean",fill="Method",title="RQ4: PASS-class predictive quality"),z,cap,10,4.8)
z<-primary[grepl("^delta\\..*\\.(accuracy|fail_f1)$",primary$metric),];bits<-strsplit(z$metric,".",fixed=TRUE);z$contrast<-vapply(bits,`[`,"",2);z$measure<-vapply(bits,`[`,"",3)
figure("13_rq4_paired_recovery",ggplot(z,aes(noise,value,fill=contrast))+geom_hline(yintercept=0,linetype=2)+geom_boxplot(na.rm=TRUE,outlier.size=.6)+facet_wrap(~measure,labeller=labeller(measure=pretty_labels))+scale_fill_grey(start=.85,end=.3)+scale_y_continuous(labels=scales::percent)+labs(x="Requested noise",y="Paired metric difference",fill="Contrast",title="RQ4: paired OD performance changes"),z,cap)
z<-primary[primary$metric %in% c("delta.SISON-NC.accuracy","delta.SISON-RND.accuracy"),];z$contrast<-sub("delta.","",sub(".accuracy","",z$metric,fixed=TRUE),fixed=TRUE)
figure("14_rq4_benchmark_recovery",ggplot(z,aes(noise,value,fill=contrast))+geom_hline(yintercept=0,linetype=2)+geom_boxplot(na.rm=TRUE,outlier.size=.6)+facet_wrap(~family,ncol=2)+scale_fill_grey(start=.8,end=.4)+scale_y_continuous(labels=scales::percent)+labs(x="Requested noise",y="Paired accuracy change",title="RQ4: OD recovery by benchmark family"),z,cap,9,7)
z<-cov;z$noise<-factor(paste0(z$rate*100,"%"),levels=c("5%","10%","20%"))
figure("15_experimental_coverage",ggplot(z,aes(noise,units,fill=ledger_status))+geom_col()+facet_wrap(~family,scales="free_y")+scale_fill_grey(start=.9,end=.25,labels=c(ATTEMPTED_UNVERIFIED="Attempted unverified",FAILED="Failed",INTERRUPTED_UNRESOLVED="Interrupted unresolved",TERMINAL_TIMEOUT="Historical timeout",VERIFIED="Verified"))+guides(fill=guide_legend(nrow=2))+labs(x="Requested noise",y="Original planned units",fill="Disposition",title="Experimental coverage and attrition"),z,"All 8,550 original identities: 8,347 verified and 203 excluded. Panel y-scales differ.\nTerminal classifications remain distinct; excluded experiments are not zero-quality measurements.",9,6)
z<-primary[grepl("^condition\\..*\\.condition_seconds$",primary$metric),];z$condition<-factor(vapply(strsplit(z$metric,".",fixed=TRUE),`[`,"",2),levels=names(palette))
runtime_caption<-paste(strwrap("Computational condition runtime for prospective lexical configuration representatives. Each observation is the arithmetic mean over defined verified seeds for one configuration at one requested noise level. The 5%, 10% and 20% levels are pooled within each benchmark panel, giving 265 configuration-rate observations per condition: Codeflaws 220, Checksum 12, Syllables 21 and QuixBugs 12. Box statistics are calculated on log10-transformed seconds: median, quartiles and whiskers using the 1.5×IQR rule; outliers are shown. Timings describe complete units and are distinct from trusted-query effort.",width=115),collapse="\n")
figure("16_computational_runtime",ggplot(z,aes(condition,value,fill=condition))+geom_boxplot(na.rm=TRUE,outlier.size=.6)+facet_wrap(~family)+scale_fill_manual(values=palette)+scale_y_log10()+labs(x="Condition",y="Mean condition seconds (log scale)",title="Computational runtime on complete units")+guides(fill="none"),z,runtime_caption,9,6)
z<-u[!is.na(u$worker_seconds),];z$outcome<-ifelse(z$verified,"Verified complete",ifelse(z$failure_class %in% c("UNIT_WALL_TIMEOUT","HISTORICAL_TERMINAL_TIMEOUT"),"Timeout (censored)","Other incomplete"))
figure("17_worker_runtime_and_timeouts",ggplot(z,aes(worker_seconds,fill=outcome))+geom_histogram(binwidth=30,boundary=0,position="stack")+geom_vline(xintercept=900,linetype=2)+scale_fill_grey(start=.9,end=.3)+labs(x="Observed worker wall seconds",y="Units",title="Worker runtime and censored timeout observations"),z,"All available worker terminal runtimes, including incomplete attempts. The dashed line is the 900-second limit.\nTimeout observations are censored; no completion-time imputation is performed.",9,4.8)
z<-O[O$aggregation=="equal_configuration" & O$metric %in% c("rq2.OVERALL.f1","delta.SISON-RND.corrected_per_query","delta.SISON-NC.accuracy"),];z$noise<-factor(paste0(z$rate*100,"%"),levels=c("5%","10%","20%"))
pop_labels<-c(combined_all_subjects="Combined / all subjects",combined_representative="Combined / representatives",prospective_all_subjects="Prospective / all subjects",prospective_representative="Prospective / representatives")
figure("18_population_sensitivity",ggplot(z,aes(noise,mean,group=population,linetype=population,shape=population))+geom_line()+geom_point(size=2)+facet_wrap(~metric,scales="free_y",nrow=1,labeller=labeller(metric=as_labeller(c("rq2.OVERALL.f1"="Detection F1","delta.SISON-RND.corrected_per_query"="SISON - RND corrections/query","delta.SISON-NC.accuracy"="SISON - NC accuracy"))))+scale_linetype_discrete(labels=pop_labels)+scale_shape_discrete(labels=pop_labels)+guides(linetype=guide_legend(nrow=2),shape=guide_legend(nrow=2))+labs(x="Requested noise",y="Equal-configuration mean",linetype="Population",shape="Population",title="Historical/prospective and configuration sensitivity"),z,"Available-configuration means; full denominators and missing configurations are reported in summary tables.\nAll-subject views average within subject first, then give each exact configuration equal weight.",11,5)
save_table(do.call(rbind,manifest),"figure_manifest")
capture.output(sessionInfo(),file=file.path(root,"provenance","R-sessionInfo.txt"))
save_table(as.data.frame(installed.packages()[,c("Package","Version")]),"R-package-versions","provenance")
message("R analysis complete: ",length(manifest)," figures in PDF and 400-dpi PNG")
