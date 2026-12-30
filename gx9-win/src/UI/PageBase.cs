using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Windows.Forms;

namespace NovaGx9
{
    class WizardPage : UserControl
    {
        protected MainForm M;
        protected AppState S { get { return M.S; } }

        public string StepLabel = "";
        public string PageTitle = "";
        public string PageSubtitle = "";
        public string Hint = "";

        protected Panel Body;
        protected int W = 736;
        protected int CurY = 2;

        Label stepLabel;
        Label titleLabel;
        Label subtitleLabel;
        bool layoutLocked;

        readonly Dictionary<Control, Rectangle> responsiveBase = new Dictionary<Control, Rectangle>();
        bool responsiveReady;
        bool responsiveBusy;
        float responsiveBaseBodyWidth;

        public WizardPage(MainForm m)
        {
            M = m;
            BackColor = T.Bg;
            SetStyle(ControlStyles.OptimizedDoubleBuffer, true);

            stepLabel = new Label();
            stepLabel.Font = T.FStep;
            stepLabel.ForeColor = T.Accent;
            stepLabel.AutoSize = false;
            stepLabel.BackColor = Color.Transparent;
            stepLabel.SetBounds(44, 9, 400, 16);

            titleLabel = new Label();
            titleLabel.Font = T.FTitle;
            titleLabel.ForeColor = T.Text;
            titleLabel.AutoSize = false;
            titleLabel.BackColor = Color.Transparent;
            titleLabel.UseMnemonic = false;
            titleLabel.SetBounds(44, 25, 760, 36);

            subtitleLabel = new Label();
            subtitleLabel.Font = T.FBody;
            subtitleLabel.ForeColor = T.Text2;
            subtitleLabel.AutoSize = false;
            subtitleLabel.BackColor = Color.Transparent;
            subtitleLabel.UseMnemonic = false;
            subtitleLabel.SetBounds(44, 62, 760, 22);

            Body = new Panel();
            Body.AutoScroll = true;
            Body.BackColor = T.Bg;
            Body.SetBounds(44, 93, 760, 400);

            Controls.Add(stepLabel);
            Controls.Add(titleLabel);
            Controls.Add(subtitleLabel);
            Controls.Add(Body);
        }

        public void SetStepLabel(string text)
        {
            stepLabel.Text = text;
        }

        public void ApplyTexts()
        {
            titleLabel.Text = PageTitle;
            subtitleLabel.Text = PageSubtitle;
        }

        protected override void OnResize(EventArgs e)
        {
            base.OnResize(e);
            if (layoutLocked) return;
            float s = T.DpiScale;
            int w = Math.Max(0, Width - (int)Math.Round(88 * s));
            int h = Math.Max(0, Height - (int)Math.Round(100 * s));
            if (stepLabel != null) stepLabel.Width = w;
            if (titleLabel != null) titleLabel.Width = w;
            if (subtitleLabel != null) subtitleLabel.Width = w;
            Body.SetBounds((int)Math.Round(44 * s), (int)Math.Round(93 * s), w, h);
            ApplyResponsiveLayout();
        }

        /// <summary>记录默认窗口尺寸下的正文基准布局，供窗口变宽/最大化时按比例横向拉伸。</summary>
        public void InitResponsiveLayout()
        {
            responsiveBase.Clear();
            responsiveBaseBodyWidth = 760f * T.DpiScale;
            CaptureResponsive(Body);
            responsiveReady = true;
        }

        void CaptureResponsive(Control parent)
        {
            foreach (Control c in parent.Controls)
            {
                responsiveBase[c] = c.Bounds;
                if (c.Controls.Count > 0) CaptureResponsive(c);
            }
        }

        static bool InsideOptionCard(Control c)
        {
            Control p = c.Parent;
            while (p != null)
            {
                if (p is OptionCard) return true;
                p = p.Parent;
            }
            return false;
        }

        void ApplyResponsiveLayout()
        {
            if (!responsiveReady || responsiveBusy || Body == null) return;
            if (Body.Width <= 0 || responsiveBaseBodyWidth <= 0) return;
            responsiveBusy = true;
            try
            {
                float k = Body.Width / responsiveBaseBodyWidth;
                if (k < 0.999f) k = 1f;
                if (Math.Abs(k - 1f) < 0.002f)
                {
                    bool dirty = false;
                    foreach (KeyValuePair<Control, Rectangle> kv in responsiveBase)
                    {
                        Control c = kv.Key;
                        if (c is Pill || c is LinkButton || InsideOptionCard(c)) continue;
                        if (c.Left != kv.Value.Left || c.Width != kv.Value.Width) { dirty = true; break; }
                    }
                    if (!dirty) return;
                }
                Body.SuspendLayout();
                foreach (KeyValuePair<Control, Rectangle> kv in responsiveBase)
                {
                    Control c = kv.Key;
                    if (c.IsDisposed) continue;
                    if (c is Pill || c is LinkButton || InsideOptionCard(c)) continue;
                    Rectangle b = kv.Value;
                    c.Left = (int)Math.Round(b.Left * k);
                    c.Width = Math.Max(1, (int)Math.Round(b.Width * k));
                }
                foreach (KeyValuePair<Control, Rectangle> kv in responsiveBase)
                {
                    Pill pill = kv.Key as Pill;
                    if (pill == null || pill.IsDisposed || pill.Parent == null) continue;
                    pill.Left = Math.Max(0, pill.Parent.Width - pill.Width - T.U(24));
                }
                Body.ResumeLayout();
            }
            catch
            {
                try { Body.ResumeLayout(); } catch { }
            }
            finally { responsiveBusy = false; }
        }

        public void LockLayout(bool value)
        {
            layoutLocked = value;
        }

        public virtual void OnEnter()
        {
        }

        public virtual bool CanNext
        {
            get { return true; }
        }

        public virtual string NextText
        {
            get { return "下一步"; }
        }

        protected void Add(Control c, int height)
        {
            c.SetBounds(0, CurY, W, height);
            Body.Controls.Add(c);
            CurY += height + 12;
        }

        protected void AddRaw(Control c, int height, int gap)
        {
            c.SetBounds(0, CurY, W, height);
            Body.Controls.Add(c);
            CurY += height + gap;
        }

        protected void Space(int height)
        {
            CurY += height;
        }

        protected void UpdateNav()
        {
            M.UpdateNav();
        }

        public void ScrollBodyToBottom()
        {
            try
            {
                Body.AutoScrollPosition = new Point(0, Body.VerticalScroll.Maximum);
            }
            catch { }
        }

        protected Label Label(string text, Font font, Color color)
        {
            Label l = new Label();
            l.Text = text;
            l.Font = font;
            l.ForeColor = color;
            l.AutoSize = false;
            l.BackColor = Color.Transparent;
            l.UseMnemonic = false;
            return l;
        }

        protected Label H2(string text)
        {
            if (CurY > 2) Space(4);
            Panel bar = new Panel();
            bar.BackColor = T.Accent;
            bar.SetBounds(0, CurY + 4, 4, 18);
            Body.Controls.Add(bar);
            Label l = Label(text, T.FH2, T.Text);
            l.SetBounds(14, CurY, W - 14, 26);
            Body.Controls.Add(l);
            CurY += 26 + 12;
            return l;
        }

        protected Label P(string text)
        {
            Label l = Label(text, T.FBody, T.Text);
            int h = T.MeasureHeight(text, T.FBody, W) + 2;
            Add(l, h);
            return l;
        }

        protected Label Small(string text)
        {
            Label l = Label(text, T.FSmall, T.Text2);
            int h = T.MeasureHeight(text, T.FSmall, W) + 2;
            Add(l, h);
            return l;
        }

        protected Label Muted(string text)
        {
            Label l = Label(text, T.FSmall, T.Muted);
            int h = T.MeasureHeight(text, T.FSmall, W) + 2;
            Add(l, h);
            return l;
        }

        protected Label Bold(string text)
        {
            Label l = Label(text, T.FBodyBold, T.Text);
            int h = T.MeasureHeight(text, T.FBodyBold, W) + 2;
            Add(l, h);
            return l;
        }

        protected Label Bullet(string text)
        {
            Label l = Label("•   " + text, T.FBody, T.Text);
            int h = T.MeasureHeight("•   " + text, T.FBody, W - 6) + 2;
            AddRaw(l, h, 6);
            return l;
        }

        protected CardPanel InfoPanel(string text, Color back, Color border, Color fore, Color stripe)
        {
            CardPanel card = new CardPanel();
            card.FillColor = back;
            card.BorderColor = border;
            card.Stripe = stripe;
            card.Radius = 8;

            Label l = Label(text, T.FBody, fore);
            l.SetBounds(18, 10, W - 40, T.MeasureHeight(text, T.FBody, W - 40) + 2);
            card.Controls.Add(l);
            int h = l.Height + 20;
            Add(card, h);
            return card;
        }

        protected CardPanel Success(string text)
        {
            return InfoPanel(text, T.SuccessBg, Color.FromArgb(178, 227, 216), T.Success, T.Success);
        }

        protected CardPanel Danger(string text)
        {
            return InfoPanel(text, T.DangerBg, Color.FromArgb(244, 189, 184), T.Danger, T.Danger);
        }

        protected CardPanel Warn(string text)
        {
            return InfoPanel(text, T.WarnBg, T.WarnBorder, T.WarnText, T.Gold);
        }

        protected CardPanel Info(string text)
        {
            return InfoPanel(text, T.InfoBg, T.InfoBorder, T.InfoText, Color.FromArgb(73, 134, 194));
        }

        protected CardPanel Neutral(string text)
        {
            return InfoPanel(text, Color.FromArgb(248, 250, 252), T.CardBorder, T.Text2, Color.Empty);
        }

        protected CheckBox Check(string text, bool initial)
        {
            CheckBox cb = new CheckBox();
            cb.Text = text;
            cb.Checked = initial;
            cb.Font = T.FBody;
            cb.ForeColor = T.Text;
            cb.AutoSize = false;
            cb.BackColor = Color.Transparent;
            cb.UseMnemonic = false;
            int h = T.MeasureHeight(text, T.FBody, W - 30) + 6;
            AddRaw(cb, h, 8);
            return cb;
        }

        protected RButton Primary(string text, int width)
        {
            RButton b = new RButton();
            b.Text = text;
            b.Width = width;
            b.Height = 42;
            return b;
        }

        protected RButton Secondary(string text, int width)
        {
            RButton b = new RButton();
            b.Text = text;
            b.Normal = Color.White;
            b.Hover = Color.FromArgb(241, 245, 249);
            b.Down = Color.FromArgb(226, 232, 240);
            b.Border = Color.FromArgb(203, 213, 225);
            b.ForeColor = Color.FromArgb(51, 65, 85);
            b.Width = width;
            b.Height = 42;
            return b;
        }

        protected LinkButton Link(string text, EventHandler onClick)
        {
            return Link(text, onClick, T.Accent);
        }

        protected LinkButton Link(string text, EventHandler onClick, Color color)
        {
            LinkButton b = new LinkButton();
            b.Text = text;
            b.Font = T.FBodyBold;
            b.ForeColor = color;
            b.LinkColor = color;
            b.Width = T.MeasureWidth(text, b.Font) + 14;
            b.Height = 24;
            if (onClick != null) b.Click += onClick;
            AddRaw(b, 24, 2);
            return b;
        }

        protected CardPanel WhiteCard(int height)
        {
            CardPanel c = new CardPanel();
            c.FillColor = Color.White;
            c.BorderColor = T.CardBorder;
            Add(c, height);
            return c;
        }

        /// <summary>A file row with name/description/hash and a status pill.</summary>
        protected CardPanel FileRow(string name, string subtitle, string sizeText, string shaPrefix,
            bool ok, string statusText, int height)
        {
            CardPanel card = WhiteCard(height);
            Label n = Label(name, T.FBodyBold, T.Text);
            n.SetBounds(16, 10, 300, 20);
            card.Controls.Add(n);

            Label s = Label(subtitle, T.FSmall, T.Text2);
            s.SetBounds(16, 32, 380, 18);
            card.Controls.Add(s);

            Label sz = Label(sizeText, T.FSmall, T.Text2);
            sz.SetBounds(410, 12, 140, 18);
            sz.TextAlign = ContentAlignment.MiddleRight;
            card.Controls.Add(sz);

            Label sha = Label(shaPrefix, T.FSmall, T.Muted);
            sha.SetBounds(410, 32, 140, 18);
            sha.TextAlign = ContentAlignment.MiddleRight;
            card.Controls.Add(sha);

            Pill pill = new Pill();
            pill.Set(statusText, ok ? T.SuccessBg : T.DangerBg, ok ? T.Success : T.Danger);
            pill.Location = new Point(height > 64 ? 16 : 560, height > 64 ? height - 32 : 20);
            card.Controls.Add(pill);
            if (height <= 64) pill.Location = new Point(560, (height - 24) / 2);
            return card;
        }

        /// <summary>两张内嵌样图并排展示（相机屏幕照片：服务菜单与 ROM BACKUP 选项）。</summary>
        protected void DemoPair(string resLeft, string resRight, int height)
        {
            Panel row = new Panel();
            row.BackColor = Color.Transparent;
            int gap = T.Q(10);
            int half = (W - gap) / 2;
            PictureBox a = DemoPicture(resLeft);
            a.SetBounds(0, 0, half, height);
            PictureBox b = DemoPicture(resRight);
            b.SetBounds(half + gap, 0, half, height);
            row.Controls.Add(a);
            row.Controls.Add(b);
            AddRaw(row, height, 8);
        }

        /// <summary>单张示意图（居中半宽）：用于只展示某一个确定位置，避免另一张图的画面误导当前步骤。</summary>
        protected void DemoSingle(string resName, int height)
        {
            Panel row = new Panel();
            row.BackColor = Color.Transparent;
            int half = (W - T.Q(10)) / 2;
            PictureBox a = DemoPicture(resName);
            a.SetBounds((W - half) / 2, 0, half, height);
            row.Controls.Add(a);
            AddRaw(row, height, 8);
        }

        static PictureBox DemoPicture(string resName)
        {
            PictureBox pb = new PictureBox();
            pb.BackColor = Color.FromArgb(16, 18, 22);
            pb.BorderStyle = BorderStyle.FixedSingle;
            pb.SizeMode = PictureBoxSizeMode.Zoom;
            try
            {
                byte[] data = Assets.Get(resName);
                using (MemoryStream ms = new MemoryStream(data))
                using (Image img = Image.FromStream(ms))
                    pb.Image = new Bitmap(img);
            }
            catch { }
            return pb;
        }

        public string DebugLayout()
        {
            System.Text.StringBuilder sb = new System.Text.StringBuilder();
            sb.Append("page=").Append(Size).Append(" body=").Append(Body.Bounds)
              .Append(" scroll=").Append(Body.AutoScrollPosition).Append(" min=").Append(Body.AutoScrollMinSize)
              .Append("\r\n");
            int n = 0;
            foreach (Control c in Body.Controls)
            {
                if (n++ >= 12) break;
                sb.Append("  ").Append(c.GetType().Name).Append(" ").Append(c.Bounds).Append(" vis=").Append(c.Visible).Append("\r\n");
            }
            return sb.ToString();
        }

        public void ScrollBodyToTop()
        {
            try
            {
                Body.AutoScrollPosition = new Point(0, 0);
            }
            catch { }
        }
    }
}
