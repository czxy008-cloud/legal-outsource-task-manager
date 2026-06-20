-- ============================================================
-- 法律服务外包公司工单流转与质量抽检管理系统 - 数据库初始化脚本
-- 数据库: MySQL 8.0+
-- 字符集: utf8mb4
-- 创建日期: 2026-06-21
-- ============================================================

-- ------------------------------------------------------------
-- 设置数据库参数
-- ------------------------------------------------------------
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ------------------------------------------------------------
-- 创建数据库（如不存在）
-- ------------------------------------------------------------
CREATE DATABASE IF NOT EXISTS `legal_outsource`
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE `legal_outsource`;

-- ============================================================
-- 表1: outsource_teams - 外包团队信息表
-- 描述: 存储外包律师团队的基本信息、专业领域、当前负载等
-- ============================================================
DROP TABLE IF EXISTS `outsource_teams`;
CREATE TABLE `outsource_teams` (
  `id`                BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT COMMENT '团队唯一标识ID',
  `team_name`         VARCHAR(100)     NOT NULL                COMMENT '团队名称',
  `leader_name`       VARCHAR(50)      NOT NULL                COMMENT '团队负责人姓名',
  `leader_phone`      VARCHAR(20)      NOT NULL                COMMENT '负责人联系电话',
  `leader_email`      VARCHAR(100)     DEFAULT NULL            COMMENT '负责人电子邮箱',
  `specialty_fields`  JSON             NOT NULL                COMMENT '专业领域列表，如["知识产权","合同纠纷"]',
  `total_lawyers`     INT UNSIGNED     NOT NULL DEFAULT 1      COMMENT '团队律师总人数',
  `current_load`      INT UNSIGNED     NOT NULL DEFAULT 0      COMMENT '当前处理中的案件数量（负载）',
  `max_load`          INT UNSIGNED     NOT NULL DEFAULT 10     COMMENT '最大可承载案件数',
  `quality_score`     DECIMAL(3,2)     DEFAULT 5.00            COMMENT '历史质量评分（满分10分）',
  `status`            TINYINT          NOT NULL DEFAULT 1      COMMENT '团队状态: 1-正常 0-停用',
  `created_at`        DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
  `updated_at`        DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '记录更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_team_name` (`team_name`),
  KEY `idx_status` (`status`),
  KEY `idx_current_load` (`current_load`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='外包团队信息表';

-- ============================================================
-- 表2: task_dispatches - 工单任务分发表
-- 描述: 存储案件任务的基本信息、分发状态、时间节点等
-- ============================================================
DROP TABLE IF EXISTS `task_dispatches`;
CREATE TABLE `task_dispatches` (
  `id`                  BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT COMMENT '工单唯一标识ID',
  `task_no`             VARCHAR(32)      NOT NULL                COMMENT '工单编号（业务唯一）',
  `case_title`          VARCHAR(200)     NOT NULL                COMMENT '案件标题',
  `case_description`    TEXT             NOT NULL                COMMENT '案件详细描述',
  `case_type`           VARCHAR(50)      NOT NULL                COMMENT '案件类型（专业领域）',
  `case_level`          TINYINT          NOT NULL DEFAULT 2      COMMENT '案件紧急等级: 1-紧急 2-普通 3-一般',
  `client_name`         VARCHAR(100)     NOT NULL                COMMENT '客户名称',
  `client_contact`      VARCHAR(50)      DEFAULT NULL            COMMENT '客户联系人',
  `client_phone`        VARCHAR(20)      DEFAULT NULL            COMMENT '客户联系电话',
  `team_id`             BIGINT UNSIGNED  DEFAULT NULL            COMMENT '指派的外包团队ID（外键关联outsource_teams.id）',
  `status`              TINYINT          NOT NULL DEFAULT 0      COMMENT '工单状态: 0-待分发 1-已分发/进行中 2-已提交 3-已完成 4-已退回 5-已取消',
  `dispatch_time`       DATETIME         DEFAULT NULL            COMMENT '分发时间',
  `deadline_time`       DATETIME         NOT NULL                COMMENT '要求完成截止时间',
  `submit_time`         DATETIME         DEFAULT NULL            COMMENT '外包方提交时间',
  `complete_time`       DATETIME         DEFAULT NULL            COMMENT '最终确认完成时间',
  `service_fee`         DECIMAL(10,2)    DEFAULT NULL            COMMENT '服务费用（元）',
  `deduct_fee`          DECIMAL(10,2)    DEFAULT 0.00            COMMENT '因质量问题扣除的费用（元）',
  `revision_count`      INT UNSIGNED     NOT NULL DEFAULT 0      COMMENT '修改/退回次数',
  `total_work_hours`    DECIMAL(8,2)     DEFAULT 0.00            COMMENT '累计工作小时数（由日志汇总）',
  `assigned_by`         VARCHAR(50)      DEFAULT NULL            COMMENT '分发操作人（系统自动或人工）',
  `remark`              TEXT             DEFAULT NULL            COMMENT '备注说明',
  `created_at`          DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
  `updated_at`          DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '记录更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_task_no` (`task_no`),
  KEY `fk_task_team` (`team_id`),
  KEY `idx_status` (`status`),
  KEY `idx_case_type` (`case_type`),
  KEY `idx_deadline_time` (`deadline_time`),
  KEY `idx_created_at` (`created_at`),
  -- 外键约束: 关联外包团队表，删除团队时置空
  CONSTRAINT `fk_task_dispatch_team`
    FOREIGN KEY (`team_id`)
    REFERENCES `outsource_teams` (`id`)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工单任务分发表';

-- ============================================================
-- 表3: quality_checks - 质量抽检表
-- 描述: 存储质检员对已完成案件的抽检记录、扣分、改进建议等
-- ============================================================
DROP TABLE IF EXISTS `quality_checks`;
CREATE TABLE `quality_checks` (
  `id`                  BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT COMMENT '抽检记录唯一标识ID',
  `task_id`             BIGINT UNSIGNED  NOT NULL                COMMENT '关联工单ID（外键关联task_dispatches.id）',
  `check_no`            VARCHAR(32)      NOT NULL                COMMENT '抽检单号',
  `check_type`          TINYINT          NOT NULL DEFAULT 1      COMMENT '抽检类型: 1-随机抽检 2-定向复检 3-申诉复核',
  `checker_name`        VARCHAR(50)      NOT NULL                COMMENT '质检员姓名',
  `check_time`          DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '抽检时间',
  `check_result`        TINYINT          NOT NULL                COMMENT '抽检结果: 1-合格 2-不合格需整改 3-严重不合格',
  `score`               DECIMAL(3,2)     DEFAULT NULL            COMMENT '本次抽检评分（满分10分）',
  `deduct_items`        JSON             DEFAULT NULL            COMMENT '扣分项列表，格式: [{"item":"法律适用错误","points":2,"description":"..."}]',
  `total_deduct_points` DECIMAL(3,2)     DEFAULT 0.00            COMMENT '累计扣分数',
  `improvement_suggestions` TEXT         DEFAULT NULL            COMMENT '改进建议',
  `fee_deduction`       DECIMAL(10,2)    DEFAULT 0.00            COMMENT '本次服务费用扣除金额（元）',
  `return_rework`       TINYINT          NOT NULL DEFAULT 0      COMMENT '是否退回重做: 0-否 1-是',
  `rework_deadline`     DATETIME         DEFAULT NULL            COMMENT '重做截止时间（退回时必填）',
  `rework_submit_time`  DATETIME         DEFAULT NULL            COMMENT '重做提交时间',
  `rework_check_time`   DATETIME         DEFAULT NULL            COMMENT '重做复检时间',
  `rework_passed`       TINYINT          DEFAULT NULL            COMMENT '重做是否通过: 0-未通过 1-已通过',
  `remark`              TEXT             DEFAULT NULL            COMMENT '其他备注',
  `created_at`          DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
  `updated_at`          DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '记录更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_check_no` (`check_no`),
  KEY `fk_quality_task` (`task_id`),
  KEY `idx_check_result` (`check_result`),
  KEY `idx_check_time` (`check_time`),
  KEY `idx_return_rework` (`return_rework`),
  -- 外键约束: 关联工单表，删除工单时级联删除抽检记录
  CONSTRAINT `fk_quality_check_task`
    FOREIGN KEY (`task_id`)
    REFERENCES `task_dispatches` (`id`)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='质量抽检表';

-- ============================================================
-- 表4: work_logs - 工作日志表（过程留痕）
-- 描述: 外包团队定期上传的工作日志，记录工作内容与耗时
-- ============================================================
DROP TABLE IF EXISTS `work_logs`;
CREATE TABLE `work_logs` (
  `id`            BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT COMMENT '日志ID',
  `task_id`       BIGINT UNSIGNED  NOT NULL                COMMENT '关联工单ID',
  `team_id`       BIGINT UNSIGNED  NOT NULL                COMMENT '提交团队ID',
  `log_date`      DATE             NOT NULL                COMMENT '日志日期',
  `work_content`  TEXT             NOT NULL                COMMENT '工作内容描述',
  `work_hours`    DECIMAL(4,2)     NOT NULL                COMMENT '本日工作时长（小时）',
  `stage`         VARCHAR(50)      DEFAULT NULL            COMMENT '所处阶段: 案情分析/法律检索/文书起草/内部审核等',
  `operator_name` VARCHAR(50)      DEFAULT NULL            COMMENT '具体操作律师姓名',
  `created_at`    DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
  PRIMARY KEY (`id`),
  KEY `fk_worklog_task` (`task_id`),
  KEY `fk_worklog_team` (`team_id`),
  KEY `idx_log_date` (`log_date`),
  CONSTRAINT `fk_worklog_task` FOREIGN KEY (`task_id`) REFERENCES `task_dispatches` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_worklog_team` FOREIGN KEY (`team_id`) REFERENCES `outsource_teams` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='工作日志表';

-- ============================================================
-- 表5: draft_versions - 草稿版本表（过程留痕）
-- 描述: 记录外包方上传的阶段性草稿版本，用于追踪修改次数
-- ============================================================
DROP TABLE IF EXISTS `draft_versions`;
CREATE TABLE `draft_versions` (
  `id`            BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT COMMENT '草稿版本ID',
  `task_id`       BIGINT UNSIGNED  NOT NULL                COMMENT '关联工单ID',
  `team_id`       BIGINT UNSIGNED  NOT NULL                COMMENT '提交团队ID',
  `version_no`    INT UNSIGNED     NOT NULL                COMMENT '版本号（从1开始递增）',
  `file_name`     VARCHAR(200)     NOT NULL                COMMENT '文件名称',
  `file_path`     VARCHAR(500)     NOT NULL                COMMENT '文件存储路径',
  `file_size`     BIGINT UNSIGNED  DEFAULT NULL            COMMENT '文件大小（字节）',
  `version_desc`  VARCHAR(500)     DEFAULT NULL            COMMENT '版本说明（修改内容摘要）',
  `uploader_name` VARCHAR(50)      DEFAULT NULL            COMMENT '上传人',
  `upload_time`   DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '上传时间',
  `is_final`      TINYINT          NOT NULL DEFAULT 0      COMMENT '是否最终提交版本: 0-否 1-是',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_task_version` (`task_id`, `version_no`),
  KEY `fk_draft_task` (`task_id`),
  KEY `fk_draft_team` (`team_id`),
  CONSTRAINT `fk_draft_task` FOREIGN KEY (`task_id`) REFERENCES `task_dispatches` (`id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_draft_team` FOREIGN KEY (`team_id`) REFERENCES `outsource_teams` (`id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='草稿版本表';

-- ============================================================
-- 表6: check_records - 抽检批次表
-- 描述: 记录抽检批次信息，用于按比例抽取已完成案件
-- ============================================================
DROP TABLE IF EXISTS `check_batches`;
CREATE TABLE `check_batches` (
  `id`              BIGINT UNSIGNED  NOT NULL AUTO_INCREMENT COMMENT '批次ID',
  `batch_no`        VARCHAR(32)      NOT NULL                COMMENT '抽检批次号',
  `check_type`      TINYINT          NOT NULL DEFAULT 1      COMMENT '抽检类型: 1-随机抽检 2-专项抽检',
  `sampling_ratio`  DECIMAL(5,2)     NOT NULL                COMMENT '抽检比例（%），如 20.00 表示20%',
  `total_tasks`     INT UNSIGNED     NOT NULL DEFAULT 0      COMMENT '本期可抽检案件总数',
  `sampled_count`   INT UNSIGNED     NOT NULL DEFAULT 0      COMMENT '实际抽检数',
  `checker_name`    VARCHAR(50)      DEFAULT NULL            COMMENT '负责质检员',
  `start_date`      DATE             NOT NULL                COMMENT '抽检起始日期（案件完成时间起）',
  `end_date`        DATE             NOT NULL                COMMENT '抽检结束日期（案件完成时间止）',
  `status`          TINYINT          NOT NULL DEFAULT 0      COMMENT '批次状态: 0-待执行 1-抽检中 2-已完成',
  `created_at`      DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_batch_no` (`batch_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='抽检批次表';

-- ------------------------------------------------------------
-- 恢复外键检查
-- ------------------------------------------------------------
SET FOREIGN_KEY_CHECKS = 1;

-- ============================================================
-- 初始化测试数据
-- ============================================================

-- 插入示例外包团队
INSERT INTO `outsource_teams`
  (`team_name`, `leader_name`, `leader_phone`, `leader_email`,
   `specialty_fields`, `total_lawyers`, `current_load`, `max_load`, `quality_score`, `status`)
VALUES
  ('智权律师团队',  '张明', '13800138001', 'zhangming@zhiquan.com', '["知识产权","商标专利"]',     5, 2, 10, 8.50, 1),
  ('合正商事团队',  '李华', '13800138002', 'lihua@hezheng.com',     '["合同纠纷","公司法务"]',     6, 3, 12, 9.10, 1),
  ('信达劳动法律部','王芳', '13800138003', 'wangfang@xinda.com',    '["劳动争议","人力资源"]',     4, 1, 8,  7.80, 1),
  ('鼎言诉讼团队',  '刘强', '13800138004', 'liuqiang@dingyan.com',  '["民事诉讼","商事仲裁"]',     7, 5, 15, 8.20, 1);

COMMIT;

-- ============================================================
-- 脚本结束
-- ============================================================
